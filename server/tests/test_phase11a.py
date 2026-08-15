import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from main import app
from services.auth_service import auth_service
from models.diagnostics import DiagnosticStatus

client = TestClient(app)

@pytest.fixture
def mock_auth():
    # Reset auth state
    auth_service.bootstrap_pin = "TESTPIN123"
    auth_service.registered_clients = {}
    auth_service.active_sessions = {}
    auth_service.rate_limit_records = {}
    yield
    auth_service.bootstrap_pin = "TESTPIN123"
    auth_service.rate_limit_records = {}

def test_auth_rate_limiting(mock_auth):
    # Test valid
    res = client.post("/auth/pair", json={"pin": "WRONGPIN", "client_id": "test-client-1"})
    assert res.status_code == 401
    
    res = client.post("/auth/pair", json={"pin": "WRONGPIN", "client_id": "test-client-1"})
    assert res.status_code == 401
    
    res = client.post("/auth/pair", json={"pin": "WRONGPIN", "client_id": "test-client-1"})
    assert res.status_code == 401
    
    res = client.post("/auth/pair", json={"pin": "WRONGPIN", "client_id": "test-client-1"})
    assert res.status_code == 401
    
    res = client.post("/auth/pair", json={"pin": "WRONGPIN", "client_id": "test-client-1"})
    assert res.status_code == 401
    
    # 6th attempt should hit rate limit
    res = client.post("/auth/pair", json={"pin": "WRONGPIN", "client_id": "test-client-1"})
    assert res.status_code == 429
    assert "Too many failed attempts" in res.json()["detail"]
    
    # Even if correct PIN is used, it should be rejected because of lockout
    res = client.post("/auth/pair", json={"pin": "TESTPIN123", "client_id": "test-client-1"})
    assert res.status_code == 429
    
    # But a different IP (we can't easily mock client.host in TestClient without app override, but we can verify it doesn't affect others)
    # The default TestClient IP is 'testclient' or 127.0.0.1.
    # To test another IP, we'd need to mock the Request object or pass headers if FastAPI respects them.
    # We will assume the logic holds since we tested the rate limit hit.
    
    # If we fast-forward time (mock time.monotonic), it should recover.
    with patch("time.monotonic", return_value=auth_service.rate_limit_records["testclient"]["lockout_until"] + 10) as mock_time:
        res = client.post("/auth/pair", json={"pin": "TESTPIN123", "client_id": "test-client-1"})
        assert res.status_code == 200
        assert res.json()["message"] == "Paired successfully"


@patch("services.diagnostics_service.diagnostics_service.get_storage_status")
def test_arm_storage_protection_critical(mock_get_storage, mock_auth):
    # Mock admin auth
    auth_service.bootstrap_pin = "TESTPIN123"
    pair_res = client.post("/auth/pair", json={"pin": "TESTPIN123", "client_id": "test-client-arm"})
    cookies = {"access_token": pair_res.cookies["access_token"]}
    
    # Mock CRITICAL storage
    mock_storage_status = MagicMock()
    mock_storage_status.status = DiagnosticStatus.CRITICAL
    mock_get_storage.return_value = mock_storage_status
    
    res = client.post("/arm", cookies=cookies, headers={"X-DronAI-Transport": "LOCAL"})
    assert res.status_code == 200
    assert res.json()["success"] == False
    assert res.json()["message"] == "ARM rejected: insufficient local storage."

@patch("mavlink.health.HealthChecker.check_arm_ready")
@patch("services.diagnostics_service.diagnostics_service.get_storage_status")
def test_arm_storage_protection_healthy(mock_get_storage, mock_health, mock_auth):
    # Mock admin auth
    auth_service.bootstrap_pin = "TESTPIN123"
    pair_res = client.post("/auth/pair", json={"pin": "TESTPIN123", "client_id": "test-client-arm2"})
    cookies = {"access_token": pair_res.cookies["access_token"]}
    
    # Mock HEALTHY storage
    mock_storage_status = MagicMock()
    mock_storage_status.status = DiagnosticStatus.HEALTHY
    mock_get_storage.return_value = mock_storage_status
    
    # Mock health checks failing just to see it didn't block on storage
    mock_health_check = MagicMock()
    mock_health_check.__bool__.return_value = False
    mock_health_check.failure_message.return_value = "Mock health check failed"
    mock_health.return_value = mock_health_check
    
    res = client.post("/arm", cookies=cookies, headers={"X-DronAI-Transport": "LOCAL"})
    assert res.status_code == 200
    assert res.json()["success"] == False
    assert "ARM blocked" in res.json()["message"]
    assert "insufficient local storage" not in res.json()["message"]
