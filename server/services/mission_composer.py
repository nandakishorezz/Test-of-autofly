from typing import Any, Dict, Tuple
from models.mission import Mission
from services.behavior_registry import get_intent, get_builder
from services.parameter_validator import validate_parameters

def compose_mission(
    geometry_type: str,
    geometry_payload: Any,
    intent_id: str,
    parameters: Dict[str, Any],
    home: Any = None,
    mission_name: str = None
) -> Tuple[Mission, Any]:
    """
    Composes a deterministic mission from a geometry and an intent.
    
    1. Validates mission type against supported geometry types.
    2. Resolves the Intent ID from the static registry.
    3. Validates the provided parameters (applying defaults, checking limits).
    4. Executes the deterministic builder.
    """
    # 2. Resolve Intent ID
    intent = get_intent(intent_id)
    
    # 3. Validate mission type
    if geometry_type not in intent.supported_mission_types:
        raise ValueError(f"Geometry type '{geometry_type}' is not supported by intent '{intent_id}'")
        
    # 4. Validate parameters
    validated_params = validate_parameters(intent, parameters)
    
    # 5. Invoke ONLY the registered deterministic builder
    builder = get_builder(intent_id)
    
    # 6. Construct the Mission object
    mission, plan_info = builder(
        geometry_payload=geometry_payload,
        mission_type=geometry_type,
        params=validated_params,
        home=home,
        mission_name=mission_name
    )
    
    # 7. Return the canonical Mission
    return mission, plan_info
