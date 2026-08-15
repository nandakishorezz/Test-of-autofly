from typing import Any, Dict
from models.intent import IntentDefinition

class ParameterValidationError(ValueError):
    """Raised when parameters fail validation against an IntentDefinition."""
    pass

def validate_parameters(intent: IntentDefinition, provided_params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validates provided parameters against the intent definition.
    - Applies defaults
    - Enforces required parameters
    - Enforces types
    - Checks min/max boundaries
    - Rejects unknown parameters
    """
    validated = {}
    allowed_keys = {p.name for p in intent.parameters}
    
    # Reject unknown parameters
    for key in provided_params:
        if key not in allowed_keys:
            raise ParameterValidationError(f"Unknown parameter '{key}' for intent '{intent.intent_id}'.")
            
    for param_def in intent.parameters:
        val = provided_params.get(param_def.name)
        
        # Apply default if missing
        if val is None:
            if param_def.default is not None:
                val = param_def.default
            elif param_def.required:
                raise ParameterValidationError(f"Required parameter '{param_def.name}' is missing.")
            else:
                continue # Optional and omitted
                
        # Type validation
        try:
            if param_def.type == "float":
                val = float(val)
            elif param_def.type == "int":
                val = int(val)
            elif param_def.type == "bool":
                if isinstance(val, str):
                    val = val.lower() in ("true", "1", "yes")
                else:
                    val = bool(val)
            elif param_def.type == "str":
                val = str(val)
            else:
                raise ParameterValidationError(f"Unsupported parameter type '{param_def.type}' defined in registry.")
        except (ValueError, TypeError):
            raise ParameterValidationError(f"Parameter '{param_def.name}' must be of type {param_def.type}.")
            
        # Boundary validation
        if param_def.minimum is not None and val < param_def.minimum:
            raise ParameterValidationError(f"Parameter '{param_def.name}' value {val} is below minimum {param_def.minimum}.")
        if param_def.maximum is not None and val > param_def.maximum:
            raise ParameterValidationError(f"Parameter '{param_def.name}' value {val} is above maximum {param_def.maximum}.")
            
        validated[param_def.name] = val
        
    return validated
