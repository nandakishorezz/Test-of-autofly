import pytest
import secrets
from fastapi.testclient import TestClient
from main import app
from services.auth_service import auth_service, Role

# Need to mock the request client IP in the TestClient to simulate "remote"
# TestClient doesn't directly support this easily without middleware or overriding scope.
# But Starlette TestClient accepts `client=(host, port)`.

@pytest.fixture(autouse=True)
def wipe_auth():
    """Wipe auth state between tests."""
    auth_service.active_sessions.clear()
    auth_service.registered_clients.clear()

def test_1_local_arm_allowed():
    client_id = "test_local_fo"
    refresh = secrets.token_urlsafe(64)
    auth_service.registered_clients[client_id] = {
        "hashed_refresh_token": auth_service._hash_token(refresh),
        "role": Role.FLIGHT_OPERATOR.value
    }
    access = auth_service.login_with_refresh(client_id, refresh)
    
    # Explicit LOCAL context declared by client
    with TestClient(app) as client:
        res = client.post("/arm", cookies={"access_token": access}, headers={"X-DronAI-Transport": "LOCAL"})
        assert res.status_code == 200
        # Will fail vehicle rejection, but not 403.
        assert "rejected" in res.json()["message"] or "blocked" in res.json()["message"]

def test_2_remote_arm_rejected():
    client_id = "test_remote_fo"
    refresh = secrets.token_urlsafe(64)
    auth_service.registered_clients[client_id] = {
        "hashed_refresh_token": auth_service._hash_token(refresh),
        "role": Role.FLIGHT_OPERATOR.value
    }
    access = auth_service.login_with_refresh(client_id, refresh)
    
    # Explicit REMOTE context declared by client
    with TestClient(app) as client:
        res = client.post("/arm", cookies={"access_token": access}, headers={"X-DronAI-Transport": "REMOTE"})
        assert res.status_code == 403
        assert "disabled remotely" in res.json()["detail"]

def test_3_remote_land_allowed():
    client_id = "test_remote_fo2"
    refresh = secrets.token_urlsafe(64)
    auth_service.registered_clients[client_id] = {
        "hashed_refresh_token": auth_service._hash_token(refresh),
        "role": Role.FLIGHT_OPERATOR.value
    }
    access = auth_service.login_with_refresh(client_id, refresh)
    
    # Explicit REMOTE context declared by client
    with TestClient(app) as client:
        res = client.post("/land", cookies={"access_token": access}, headers={"X-DronAI-Transport": "REMOTE"})
        assert res.status_code == 200
        assert "rejected" in res.json()["message"] or "Landing" in res.json()["message"] or "blocked" in res.json()["message"] or "connected" in res.json()["message"]

def test_4_remote_start_rejected():
    client_id = "test_remote_fo3"
    refresh = secrets.token_urlsafe(64)
    auth_service.registered_clients[client_id] = {
        "hashed_refresh_token": auth_service._hash_token(refresh),
        "role": Role.FLIGHT_OPERATOR.value
    }
    access = auth_service.login_with_refresh(client_id, refresh)
    
    # Explicit REMOTE context declared by client
    with TestClient(app) as client:
        res = client.post("/start", cookies={"access_token": access}, headers={"X-DronAI-Transport": "REMOTE"})
        assert res.status_code == 403
        assert "disabled remotely" in res.json()["detail"]

def test_5_public_identity_available_remotely():
    with TestClient(app) as client:
        res = client.get("/agent/identity", headers={"X-DronAI-Transport": "REMOTE"})
        assert res.status_code == 200
        assert "agent_id" in res.json()
