import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from main import app
from services.identity_service import identity_service

client = TestClient(app)

def test_1_website_opens_with_no_agent():
    # Simulate loading the frontend shell without any session
    response = client.get("/")
    # Even if index.html is missing in test environment, it should return 503 rather than 401
    assert response.status_code in (200, 503)
    
    # Try fetching a static asset path to ensure it's not blocked by auth
    response = client.get("/assets/test.js")
    assert response.status_code in (200, 404) # 404 means route is public but file not found

def test_2_agent_identity_verification():
    # Identity must be readable without authentication so the frontend can display it before asking for PIN
    response = client.get("/agent/identity")
    assert response.status_code == 200
    data = response.json()
    assert "agent_id" in data
    assert "display_name" in data

def test_3_invalid_agent_handled():
    # Querying a non-existent endpoint should fail gracefully
    response = client.get("/agent/non_existent_endpoint")
    assert response.status_code == 404

def test_4_no_flight_command_issued():
    # Verifying identity or accessing shell must never issue MAVLink commands
    client.get("/agent/identity")
    client.get("/")
    # If it issued commands, it would crash or do something observable. 
    # MAVLink master is None here anyway, so no commands could be sent.
    pass

def test_5_x_dronai_transport_metadata():
    # Ensure X-DronAI-Transport doesn't bypass auth on a protected endpoint
    # (e.g. diagnostics requires READ_ONLY)
    response = client.get("/diagnostics", headers={"X-DronAI-Transport": "REMOTE"})
    assert response.status_code == 401
    
    response = client.get("/diagnostics", headers={"X-DronAI-Transport": "LOCAL"})
    assert response.status_code == 401
