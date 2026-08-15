import json
import os
import pytest
from fastapi.testclient import TestClient
from pathlib import Path

from config import BASE_DIR
from main import app
from services.identity_service import IdentityService

@pytest.fixture(autouse=True)
def setup_teardown():
    # Setup: ensure clean slate for tests
    identity_path = BASE_DIR / "data" / "agent_identity.json"
    if identity_path.exists():
        identity_path.unlink()
    
    yield
    
    # Teardown
    if identity_path.exists():
        identity_path.unlink()

def test_first_startup_generates_identity():
    # Instantiate service when no file exists
    service = IdentityService()
    identity_path = BASE_DIR / "data" / "agent_identity.json"
    
    assert identity_path.exists()
    
    with open(identity_path, "r") as f:
        data = json.load(f)
        
    assert "agent_id" in data
    assert data["agent_id"].startswith("DRONAI-")
    
def test_identity_survives_restart():
    # First boot
    service1 = IdentityService()
    id1 = service1.get_identity()["agent_id"]
    
    # Simulate restart
    service2 = IdentityService()
    id2 = service2.get_identity()["agent_id"]
    
    assert id1 == id2, "Identity should not change on restart"

def test_malformed_identity_fails_safely():
    identity_path = BASE_DIR / "data" / "agent_identity.json"
    identity_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write malformed json
    with open(identity_path, "w") as f:
        f.write("{ bad_json: ")
        
    with pytest.raises(RuntimeError, match="malformed"):
        IdentityService()

def test_api_endpoint_returns_identity():
    # Ensure identity is generated
    from services.identity_service import identity_service
    expected_id = identity_service.get_identity()["agent_id"]
    
    client = TestClient(app)
    response = client.get("/agent/identity")
    
    assert response.status_code == 200
    data = response.json()
    assert data["agent_id"] == expected_id
    assert "pixhawk_system_id" in data
