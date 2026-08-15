import pytest
from fastapi.testclient import TestClient
import json
from unittest.mock import patch, MagicMock

from main import app
from services.auth_service import auth_service, Role
from models.diagnostics import DiagnosticStatus

client = TestClient(app)

@pytest.fixture
def auth_cookies():
    # Provide a READ_ONLY session
    client_id = "test-client"
    auth_service.registered_clients[client_id] = {
        "role": Role.READ_ONLY.value,
        "paired_at": "2026-01-01T00:00:00Z"
    }
    
    # We need to bypass the refresh mechanism and just inject an active session
    from services.auth_service import Session
    from datetime import datetime, timedelta
    access_token = "test-access-token"
    auth_service.active_sessions[access_token] = Session(
        client_id=client_id,
        role=Role.READ_ONLY,
        expires_at=(datetime.utcnow() + timedelta(hours=1)).timestamp()
    )
    return {"access_token": access_token}

def test_1_unauthenticated_rejected():
    response = client.get("/diagnostics")
    assert response.status_code == 401

def test_2_authenticated_access(auth_cookies):
    response = client.get("/diagnostics", cookies=auth_cookies)
    assert response.status_code == 200
    data = response.json()
    assert "agent" in data
    assert "network" in data
    assert "pixhawk" in data

@patch("mavlink.connection.drone_state.connected", False)
def test_3_pixhawk_disconnected(auth_cookies):
    response = client.get("/diagnostics", cookies=auth_cookies)
    data = response.json()
    assert data["pixhawk"]["status"] == DiagnosticStatus.DISCONNECTED.value
    assert data["mavlink"]["status"] == DiagnosticStatus.DISCONNECTED.value
    assert data["agent"]["status"] == DiagnosticStatus.HEALTHY.value

@patch("services.camera_service.camera_service._thread", MagicMock(is_alive=lambda: False))
def test_4_camera_disconnected(auth_cookies):
    response = client.get("/diagnostics", cookies=auth_cookies)
    data = response.json()
    assert data["camera"]["status"] == DiagnosticStatus.DISCONNECTED.value
    assert data["agent"]["status"] == DiagnosticStatus.HEALTHY.value

def test_5_no_secrets_exposed(auth_cookies):
    response = client.get("/diagnostics", cookies=auth_cookies)
    data = response.json()
    auth = data["authentication"]
    assert "secrets" not in auth
    assert "bootstrap_pin" not in auth
    assert "active_sessions" in auth
