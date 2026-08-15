import pytest
from services.behavior_registry import get_intent, get_builder, BehaviorRegistryError, register
from services.mission_composer import compose_mission
from services.parameter_validator import validate_parameters, ParameterValidationError
from models.intent import IntentDefinition, ParameterDefinition
from services.grid_planner import GridParams
from models.mission import Mission
import json

def test_1_known_intent_id_resolves():
    intent = get_intent("CAPTURE_AT_WAYPOINT")
    assert intent.intent_id == "CAPTURE_AT_WAYPOINT"
    assert get_builder("CAPTURE_AT_WAYPOINT") is not None

def test_2_unknown_intent_id_rejected():
    with pytest.raises(BehaviorRegistryError):
        get_intent("INVALID_INTENT_123")
        
def test_3_stable_intent_ids():
    intent = get_intent("CONTINUOUS_VIDEO")
    assert isinstance(intent.intent_id, str)
    assert intent.intent_id == "CONTINUOUS_VIDEO"

def test_4_5_6_7_parameter_validation():
    intent = IntentDefinition(
        intent_id="TEST_INTENT",
        name="Test",
        description="Test",
        supported_mission_types=["survey"],
        version="1.0",
        safety_classification="LOW",
        parameters=[
            ParameterDefinition(name="req_float", type="float", required=True, description="req"),
            ParameterDefinition(name="opt_int", type="int", required=False, default=10, description="opt"),
            ParameterDefinition(name="opt_bool", type="bool", required=False, default=False, description="bool"),
        ]
    )
    
    # Missing required
    with pytest.raises(ParameterValidationError, match="Required parameter"):
        validate_parameters(intent, {})
        
    # Default parameters & correct types
    valid = validate_parameters(intent, {"req_float": "3.14"})
    assert isinstance(valid["req_float"], float)
    assert valid["req_float"] == 3.14
    assert valid["opt_int"] == 10
    assert valid["opt_bool"] is False
    
    # Incorrect parameter types
    with pytest.raises(ParameterValidationError, match="must be of type"):
        validate_parameters(intent, {"req_float": "not_a_float"})

def test_8_9_10_11_boundary_validation():
    intent = IntentDefinition(
        intent_id="TEST_BOUNDARY",
        name="Test",
        description="Test",
        supported_mission_types=["survey"],
        version="1.0",
        safety_classification="LOW",
        parameters=[
            ParameterDefinition(name="val", type="float", required=True, minimum=0.0, maximum=10.0, description="val"),
        ]
    )
    
    # Below minimum
    with pytest.raises(ParameterValidationError, match="below minimum"):
        validate_parameters(intent, {"val": -1.0})
        
    # Above maximum
    with pytest.raises(ParameterValidationError, match="above maximum"):
        validate_parameters(intent, {"val": 11.0})
        
    # Within bounds
    assert validate_parameters(intent, {"val": 0.0})["val"] == 0.0
    assert validate_parameters(intent, {"val": 10.0})["val"] == 10.0

def test_12_unknown_parameter_rejection():
    intent = get_intent("CONTINUOUS_VIDEO")
    with pytest.raises(ParameterValidationError, match="Unknown parameter"):
        validate_parameters(intent, {"fake_param": 1})

def test_13_wrong_mission_type_rejection():
    with pytest.raises(ValueError, match="Geometry type 'fake_type' is not supported"):
        compose_mission("fake_type", {}, "CONTINUOUS_VIDEO", {})

def test_14_to_15_deterministic_composition():
    geom = {
        "polygon": [[0.0, 0.0], [0.0, 0.001], [0.001, 0.001], [0.001, 0.0]],
        "params": GridParams(altitude_m=10, speed_ms=5, side_overlap_pct=50, front_overlap_pct=50, angle_deg=0)
    }
    
    missions = []
    for _ in range(20):
        m, info = compose_mission(
            geometry_type="survey",
            geometry_payload=geom,
            intent_id="CAPTURE_AT_WAYPOINT",
            parameters={"hold_time_s": 2.5}
        )
        assert isinstance(m, Mission)
        missions.append(m.model_dump_json())
        
    # All 20 must be completely identical
    assert len(set(missions)) == 1

def test_19_static_registry():
    # Attempting to call an arbitrary function through compose_mission must fail
    # because it strictly uses get_builder which only looks at the static dict
    with pytest.raises(BehaviorRegistryError):
        compose_mission("survey", {}, "os.system", {})
        
def test_20_no_ai_calls():
    # compose_mission executes purely offline deterministically
    geom = {
        "polygon": [[0.0, 0.0], [0.0, 0.001], [0.001, 0.001], [0.001, 0.0]],
        "params": GridParams(altitude_m=10, speed_ms=5, side_overlap_pct=50, front_overlap_pct=50, angle_deg=0)
    }
    # If this takes more than a few milliseconds, it might be calling external APIs.
    import time
    start = time.time()
    compose_mission("survey", geom, "CONTINUOUS_VIDEO", {})
    assert time.time() - start < 0.5 # should be virtually instantaneous
