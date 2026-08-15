from typing import Any, Callable, Dict, List, Tuple
from models.intent import IntentDefinition, ParameterDefinition
from models.mission import Mission
from services.grid_planner import GridParams, generate_grid_mission
from services.manual_mission_builder import ManualItemData, build_manual_mission

class BehaviorRegistryError(ValueError):
    """Raised when looking up an unknown intent."""
    pass

_registry: Dict[str, IntentDefinition] = {}
_builders: Dict[str, Callable[[Any, str, Dict[str, Any], Any, Any], Tuple[Mission, Any]]] = {}

def register(intent: IntentDefinition, builder: Callable[[Any, str, Dict[str, Any], Any, Any], Tuple[Mission, Any]]):
    """Register a deterministic intent and its builder."""
    _registry[intent.intent_id] = intent
    _builders[intent.intent_id] = builder

def get_intent(intent_id: str) -> IntentDefinition:
    if intent_id not in _registry:
        raise BehaviorRegistryError(f"Unknown Intent ID: '{intent_id}'")
    return _registry[intent_id]

def get_builder(intent_id: str) -> Callable:
    if intent_id not in _builders:
        raise BehaviorRegistryError(f"Unknown Intent ID: '{intent_id}'")
    return _builders[intent_id]


# --- DETERMINISTIC BUILDERS ---

def build_capture_at_waypoint(
    geometry_payload: Any, 
    mission_type: str, 
    params: Dict[str, Any], 
    home: Any = None, 
    mission_name: str = None
) -> Tuple[Mission, Any]:
    hold_time_s = params.get("hold_time_s", 2.0)
    
    if mission_type == "survey":
        polygon = geometry_payload["polygon"]
        grid_params = geometry_payload["params"]
        return generate_grid_mission(
            polygon, 
            grid_params, 
            home=home, 
            mission_name=mission_name, 
            capture_strategy="hover", 
            hold_time_s=hold_time_s
        )
    elif mission_type == "manual":
        items = geometry_payload["items"]
        speed_ms = geometry_payload["speed_ms"]
        acceptance_radius_m = geometry_payload.get("acceptance_radius_m")
        # In manual missions, 'hover' or hold time is encoded directly into Loiter items by the UI, 
        # but for future behavior injection, if we had a generic WP, we'd apply hold_time_s. 
        # For now, it passes straight through to manual_mission_builder.
        return build_manual_mission(
            home=home,
            items=items,
            speed_ms=speed_ms,
            mission_name=mission_name,
            acceptance_radius_m=acceptance_radius_m
        )
    else:
        raise ValueError(f"Mission type '{mission_type}' not supported by CAPTURE_AT_WAYPOINT")


def build_continuous_video(
    geometry_payload: Any, 
    mission_type: str, 
    params: Dict[str, Any], 
    home: Any = None, 
    mission_name: str = None
) -> Tuple[Mission, Any]:
    # continuous video implies we don't stop
    if mission_type == "survey":
        polygon = geometry_payload["polygon"]
        grid_params = geometry_payload["params"]
        return generate_grid_mission(
            polygon, 
            grid_params, 
            home=home, 
            mission_name=mission_name, 
            capture_strategy="continuous", 
            hold_time_s=0.0
        )
    elif mission_type == "manual":
        items = geometry_payload["items"]
        speed_ms = geometry_payload["speed_ms"]
        acceptance_radius_m = geometry_payload.get("acceptance_radius_m")
        return build_manual_mission(
            home=home,
            items=items,
            speed_ms=speed_ms,
            mission_name=mission_name,
            acceptance_radius_m=acceptance_radius_m
        )
    else:
        raise ValueError(f"Mission type '{mission_type}' not supported by CONTINUOUS_VIDEO")


# --- REGISTRATION ---

register(
    IntentDefinition(
        intent_id="CAPTURE_AT_WAYPOINT",
        name="Hover and Capture",
        description="Navigate to each waypoint, hold position, and capture an image.",
        supported_mission_types=["survey", "manual"],
        version="1.0.0",
        safety_classification="LOW_RISK",
        parameters=[
            ParameterDefinition(
                name="hold_time_s",
                type="float",
                required=False,
                default=2.0,
                minimum=0.0,
                maximum=30.0,
                description="Time to hover at each point in seconds."
            )
        ],
        examples=[
            "stop at every waypoint and take a picture",
            "hover at each point and capture an image",
            "take a photo at every mission point",
            "pause at each waypoint for the camera",
            "I want to halt at all points and capture a photo",
            "pause for some time",
            "stop for 100 seconds at every waypoint",
            "fly at 30 meters and hover for 5 seconds",
            "stop for 2 seconds at every waypoint and take a photo",
            "stop at each point",
            "stop at each point for 3 seconds",
            "stop at each point for 4 seconds and take a photo",
            "pause at waypoints for 2.5 secs"
        ]
    ),
    build_capture_at_waypoint
)

register(
    IntentDefinition(
        intent_id="CONTINUOUS_VIDEO",
        name="Continuous Flight",
        description="Fly continuously through waypoints without stopping.",
        supported_mission_types=["survey", "manual"],
        version="1.0.0",
        safety_classification="LOW_RISK",
        parameters=[],
        examples=[
            "fly continuously while recording video",
            "don't stop at the waypoints, keep recording",
            "record video from start to finish",
            "fly through all points without taking individual photos",
            "keep going and record the whole time",
            "fly continuously"
        ]
    ),
    build_continuous_video
)
