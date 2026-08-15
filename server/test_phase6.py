import pytest
from fastapi.testclient import TestClient
from main import app
from services.auth_service import auth_service, Role
import secrets
import json

@pytest.fixture
def test_client():
    with TestClient(app) as client:
        yield client

@pytest.fixture(autouse=True)
def reset_auth():
    auth_service.bootstrap_pin = "TESTPIN"
    auth_service.registered_clients = {}
    auth_service.active_sessions = {}
    auth_service._save_security()
    yield

def test_1_unauthenticated_public(test_client):
    res = test_client.get("/agent/identity")
    assert res.status_code == 200

def test_2_unauthenticated_telemetry(test_client):
    res = test_client.get("/telemetry")
    assert res.status_code == 401

def test_3_unauthenticated_mission_upload(test_client):
    res = test_client.post("/upload", json={"waypoints": []})
    assert res.status_code == 401

def test_4_unauthenticated_arm(test_client):
    res = test_client.post("/arm")
    assert res.status_code == 401

def test_7_read_only_client_attempts_arm(test_client):
    client_id = "test_ro"
    refresh = secrets.token_urlsafe(64)
    auth_service.registered_clients[client_id] = {
        "hashed_refresh_token": auth_service._hash_token(refresh),
        "role": Role.READ_ONLY.value
    }
    
    access = auth_service.login_with_refresh(client_id, refresh)
    
    res = test_client.post("/arm", cookies={"access_token": access})
    assert res.status_code == 403

def test_8_authorized_flight_operator_allowed(test_client):
    client_id = "test_fo"
    refresh = secrets.token_urlsafe(64)
    auth_service.registered_clients[client_id] = {
        "hashed_refresh_token": auth_service._hash_token(refresh),
        "role": Role.FLIGHT_OPERATOR.value
    }
    
    access = auth_service.login_with_refresh(client_id, refresh)
    
    res = test_client.post("/arm", cookies={"access_token": access}, headers={"X-DronAI-Transport": "LOCAL"})
    assert res.status_code == 200
    assert "rejected" in res.json()["message"] or "blocked" in res.json()["message"]

def test_9_expired_session(test_client):
    client_id = "test_fo"
    refresh = secrets.token_urlsafe(64)
    auth_service.registered_clients[client_id] = {
        "hashed_refresh_token": auth_service._hash_token(refresh),
        "role": Role.FLIGHT_OPERATOR.value
    }
    
    access = auth_service.login_with_refresh(client_id, refresh)
    auth_service.active_sessions[access].expires_at = 0
    
    res = test_client.post("/arm", cookies={"access_token": access})
    assert res.status_code == 401

def test_10_invalid_credential(test_client):
    res = test_client.post("/arm", cookies={"access_token": "fake_token"})
    assert res.status_code == 401
    
    res = test_client.post("/auth/refresh", cookies={"client_id": "test_fo", "refresh_token": "bad"})
    assert res.status_code == 401

def test_pairing_flow(test_client):
    res = test_client.post("/auth/pair", json={"pin": "TESTPIN"})
    assert res.status_code == 200
    assert "access_token" in res.cookies
    assert "refresh_token" in res.cookies
    
    assert auth_service.bootstrap_pin is None
    
    res = test_client.post("/auth/pair", json={"pin": "TESTPIN"})
    assert res.status_code == 401
