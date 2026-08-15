from enum import Enum
import ipaddress
from fastapi import Request, HTTPException, status
from services.auth_service import Session, Role

class TransportType(Enum):
    LOCAL = "LOCAL"
    REMOTE = "REMOTE"

class RemotePolicy(Enum):
    LOCAL_ONLY = "LOCAL_ONLY"
    REMOTE_ALLOWED = "REMOTE_ALLOWED"
    DISABLED_REMOTELY = "DISABLED_REMOTELY"

def get_transport_type(request: Request) -> TransportType:
    """
    Retrieve the explicit transport context provided by the application client.
    The client declares whether it is operating over a local or remote link 
    via the X-DronAI-Transport header. IP address is NOT used for authorization.
    """
    transport_header = request.headers.get("X-DronAI-Transport", "REMOTE").upper()
    if transport_header == "LOCAL":
        return TransportType.LOCAL
    return TransportType.REMOTE


class CommandPolicyEnforcer:
    """
    Enforces the explicit remote-command policy defined in Phase 7.
    This separates Authorization (Role) from Reachability/Transport (Remote/Local).
    """
    
    # Define the remote policy for flight commands
    POLICY_MAP = {
        "mission_start": RemotePolicy.LOCAL_ONLY,
        "arm": RemotePolicy.LOCAL_ONLY,
        "takeoff": RemotePolicy.LOCAL_ONLY,
        "land": RemotePolicy.REMOTE_ALLOWED,
        "rtl": RemotePolicy.REMOTE_ALLOWED,
        "disarm": RemotePolicy.LOCAL_ONLY,
        "mode_change": RemotePolicy.REMOTE_ALLOWED,
        "emergency_stop": RemotePolicy.REMOTE_ALLOWED,
    }

    def __init__(self, command_name: str):
        self.command_name = command_name
        self.policy = self.POLICY_MAP.get(command_name, RemotePolicy.LOCAL_ONLY)

    def enforce(self, session: Session, transport: TransportType):
        """
        Evaluate if the command is allowed given the session role and transport type.
        Raises HTTPException if denied.
        """
        # 1. Base Authorization: Ensure they have at least FLIGHT_OPERATOR role for any flight command
        if session.role not in [Role.FLIGHT_OPERATOR, Role.ADMIN]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Operation requires FLIGHT_OPERATOR privileges"
            )
            
        # 2. Remote Policy Enforcement
        if transport == TransportType.REMOTE:
            if self.policy == RemotePolicy.DISABLED_REMOTELY or self.policy == RemotePolicy.LOCAL_ONLY:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Command '{self.command_name}' is disabled remotely due to safety policy."
                )
                
        # If transport is LOCAL, or if policy is REMOTE_ALLOWED, execution proceeds.
        return True

def require_command_policy(command_name: str):
    """
    FastAPI dependency to enforce remote command policy.
    Usage: @router.post("/arm", dependencies=[Depends(require_command_policy("arm"))])
    """
    enforcer = CommandPolicyEnforcer(command_name)
    
    # We must import get_current_user here to avoid circular imports if needed, 
    # but since this is policy.py we can import it.
    from api.dependencies.auth import get_current_user
    from fastapi import Depends
    
    def policy_checker(
        request: Request,
        session: Session = Depends(get_current_user)
    ):
        transport = get_transport_type(request)
        enforcer.enforce(session, transport)
        return session
        
    return policy_checker
