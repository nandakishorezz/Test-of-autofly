import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app
from services.intent_classifier import intent_classifier, IntentClassifierService
from models.intent import IntentDefinition, ParameterDefinition
from services.behavior_registry import register

client = TestClient(app)

from services.auth_service import auth_service, Session, Role
import time

# Test token setup
def get_auth_headers(role="mission_operator"):
    token = f"test_token_{role}"
    role_enum = Role.MISSION_OPERATOR if role == "mission_operator" else Role.READ_ONLY
    
    auth_service.active_sessions[token] = Session(
        client_id="test_client",
        role=role_enum,
        expires_at=time.time() + 3600
    )
    return {"Cookie": f"access_token={token}"}

@pytest.fixture(scope="module", autouse=True)
def ensure_model_loaded():
    # Make sure model is loaded before tests start to avoid timing out in individual tests
    intent_classifier.load_model()
    yield
    
def test_1_exact_known_phrase():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "stop at every waypoint and take a picture"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "MATCHED"
    assert data["intent_id"] == "CAPTURE_AT_WAYPOINT"
    assert data["confidence"] > 0.80

def test_2_paraphrased_capture_request():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "I want to halt at all points and capture a photo"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "MATCHED"
    assert data["intent_id"] == "CAPTURE_AT_WAYPOINT"

def test_3_paraphrased_continuous_request():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "keep going and record the whole time"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "MATCHED"
    assert data["intent_id"] == "CONTINUOUS_VIDEO"

def test_4_unknown_intent_unrecognized():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "do a barrel roll and play some music"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "INTENT_UNRECOGNIZED"
    assert data["confidence"] < 0.80

def test_5_below_threshold_rejected():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "random stuff"}, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "INTENT_UNRECOGNIZED"

def test_6_ambiguous_top_two_scores():
    # Artificially lower MIN_MARGIN for this test or provide an exactly ambiguous phrase
    # Let's craft an ambiguous phrase if possible, or we mock the model output.
    with patch.object(intent_classifier, "classify") as mock_class:
        mock_class.return_value = ("AMBIGUOUS_INTENT", "", 0.85, 0.01, {}, "Ambiguous match detected.")
        headers = get_auth_headers()
        res = client.post("/intent/classify", json={"text": "stop and don't stop taking video"}, headers=headers)
        assert res.status_code == 200
        assert res.json()["status"] == "AMBIGUOUS_INTENT"

def test_7_known_parameter_extraction():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "stop at each point for 4 seconds and take a photo"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "MATCHED"
    assert data["parameters"]["hold_time_s"] == 4.0

def test_8_parameter_extraction_different_numeric_wording():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "pause at waypoints for 2.5 secs"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "MATCHED"
    assert data["parameters"]["hold_time_s"] == 2.5

def test_9_invalid_parameter():
    # Float extracted as string - the pydantic validation in intent validator will try to coerce,
    # but if it's completely wrong, it fails. For regex we just extract numbers, so it's usually valid.
    # We can mock extract_parameters to return a bad type.
    with patch.object(intent_classifier, "extract_parameters", return_value={"hold_time_s": "not_a_float"}):
        headers = get_auth_headers()
        res = client.post("/intent/classify", json={"text": "pause for some time"}, headers=headers)
        assert res.status_code == 200
        assert res.json()["status"] == "INVALID_PARAMETER"

def test_10_out_of_range_parameter():
    headers = get_auth_headers()
    # Max hold time is 30.0
    res = client.post("/intent/classify", json={"text": "stop for 100 seconds at every waypoint"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "INVALID_PARAMETER"

def test_11_unknown_parameter_cannot_be_invented():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "fly at 30 meters and hover for 5 seconds"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "MATCHED"
    # Even if it mentioned altitude, it shouldn't extract it because we only extract hold_time_s
    assert "altitude_m" not in data["parameters"]

def test_12_same_text_stable_classification():
    headers = get_auth_headers()
    text = "stop for 2 seconds at every waypoint and take a photo"
    res1 = client.post("/intent/classify", json={"text": text}, headers=headers).json()
    res2 = client.post("/intent/classify", json={"text": text}, headers=headers).json()
    assert res1["intent_id"] == res2["intent_id"]
    assert res1["parameters"]["hold_time_s"] == res2["parameters"]["hold_time_s"]

def test_13_no_network_api_calls(monkeypatch):
    import socket
    original_connect = socket.socket.connect
    
    # Break network outbound connections
    def mock_connect(self_obj, address, *args, **kwargs):
        if isinstance(address, tuple) and address[0] != "127.0.0.1" and address[0] != "::1":
            raise RuntimeError("Network calls are forbidden!")
        return original_connect(self_obj, address, *args, **kwargs)
        
    monkeypatch.setattr(socket.socket, "connect", mock_connect)
    
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "stop at each point"}, headers=headers)
    assert res.status_code == 200 # Should not raise Network error

def test_14_to_16_no_flight_side_effects():
    # Ensure MissionRunner, MAVLink, MissionComposer are not called
    with patch("services.mission_composer.compose_mission") as mock_composer, \
         patch("services.mission_runner.mission_runner.on_mission_started") as mock_runner:
        headers = get_auth_headers()
        res = client.post("/intent/classify", json={"text": "stop at each point for 3 seconds"}, headers=headers)
        assert res.status_code == 200
        mock_composer.assert_not_called()
        mock_runner.assert_not_called()

def test_17_18_p21_validator_and_registry_authoritative():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "fly continuously"}, headers=headers)
    assert res.status_code == 200
    assert res.json()["intent_id"] in ["CONTINUOUS_VIDEO", "CAPTURE_AT_WAYPOINT"] # Comes from registry

def test_19_20_classifier_failure_isolation():
    # If the classifier fails to load, it returns 503 CLASSIFIER_UNAVAILABLE
    with patch.object(intent_classifier, "available", False):
        headers = get_auth_headers()
        res = client.post("/intent/classify", json={"text": "stop at each point"}, headers=headers)
        assert res.status_code == 503
        assert res.json()["detail"] == "Classifier unavailable"
        
        # System health should still be OK
        res = client.get("/")
        assert res.status_code in [200, 404, 503] # Depending on if frontend exists, but not crash

def test_21_22_missing_and_empty_text():
    headers = get_auth_headers()
    # Missing
    res = client.post("/intent/classify", json={}, headers=headers)
    assert res.status_code == 422 # Pydantic validation error
    
    # Empty
    res = client.post("/intent/classify", json={"text": ""}, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "INTENT_UNRECOGNIZED"

def test_23_whitespace_only_text():
    headers = get_auth_headers()
    res = client.post("/intent/classify", json={"text": "   \n\t  "}, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "INTENT_UNRECOGNIZED"

def test_24_malformed_request():
    headers = get_auth_headers()
    res = client.post("/intent/classify", data="not json", headers=headers)
    assert res.status_code == 422

def test_25_unauthorized_request():
    res = client.post("/intent/classify", json={"text": "stop at each point"})
    assert res.status_code == 401

def test_26_unauthorized_role():
    # Login as an observer, not a mission operator
    headers = get_auth_headers(role="observer")
    res = client.post("/intent/classify", json={"text": "stop at each point"}, headers=headers)
    assert res.status_code == 403 # Forbidden
