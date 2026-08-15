from typing import Any, List, Optional
from pydantic import BaseModel, Field

class ParameterDefinition(BaseModel):
    name: str = Field(..., description="The parameter name.")
    type: str = Field(..., description="The data type (e.g. 'float', 'int', 'bool').")
    required: bool = Field(True, description="Whether this parameter must be provided if no default exists.")
    default: Optional[Any] = Field(None, description="The default value if omitted.")
    minimum: Optional[float] = Field(None, description="The minimum allowed value (inclusive).")
    maximum: Optional[float] = Field(None, description="The maximum allowed value (inclusive).")
    description: str = Field(..., description="Human-readable description of what this parameter does.")

class IntentDefinition(BaseModel):
    intent_id: str = Field(..., description="Stable string identifier, e.g. CAPTURE_AT_WAYPOINT")
    name: str = Field(..., description="Human-readable name.")
    description: str = Field(..., description="Explanation of the mission behavior.")
    supported_mission_types: List[str] = Field(..., description="E.g., ['survey', 'manual', 'treatment']")
    version: str = Field(..., description="Versioning of the intent behavior.")
    safety_classification: str = Field(..., description="Risk category, e.g., 'LOW_RISK'.")
    parameters: List[ParameterDefinition] = Field(default_factory=list, description="Allowed/required parameters.")
    examples: List[str] = Field(default_factory=list, description="Semantic examples for natural language classification.")
