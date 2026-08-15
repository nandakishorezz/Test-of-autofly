from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

from services.identity_service import identity_service
from mavlink.connection import drone_state

router = APIRouter(prefix="/agent", tags=["Agent"])

class AgentIdentityResponse(BaseModel):
    agent_id: str
    display_name: str
    identity_version: int
    pixhawk_system_id: Optional[int] = None
    agent_version: str = "1.0.0"

@router.get("/identity", response_model=AgentIdentityResponse)
def get_identity():
    """
    Returns the permanent technical identity of this DronAI Agent.
    This identity is generated on first boot and remains stable.
    """
    identity = identity_service.get_identity()
    
    # Expose associated hardware metadata if connected
    pixhawk_system_id = None
    if drone_state.connected:
        pixhawk_system_id = drone_state.system_id
        
    return AgentIdentityResponse(
        agent_id=identity["agent_id"],
        display_name=identity.get("display_name", "DronAI Agent"),
        identity_version=identity.get("identity_version", 1),
        pixhawk_system_id=pixhawk_system_id,
        agent_version="1.0.0"
    )
