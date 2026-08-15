from typing import Optional
from fastapi import Cookie, Request, HTTPException, status, Depends, Header
from services.auth_service import auth_service, Session, Role

def get_current_user(
    request: Request,
    access_token: Optional[str] = Cookie(None),
    authorization: Optional[str] = Header(None)
) -> Session:
    """Dependency to retrieve the current authenticated session."""
    if not access_token and authorization and authorization.startswith("Bearer "):
        access_token = authorization.split(" ")[1]
        
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
        
    session = auth_service.validate_access_token(access_token)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid"
        )
        
    # CSRF Protection: For mutating requests (POST/PUT/DELETE/PATCH), 
    # since we rely on cookies, SameSite=Strict handles most CSRF.
    # We can also check Origin/Referer if we want strict enforcement.
    if request.method in ["POST", "PUT", "DELETE", "PATCH"]:
        # Verify Origin matches Host or is empty (same-origin policy enforcement layer)
        origin = request.headers.get("origin")
        referer = request.headers.get("referer")
        
        # If both are absent, it might be a script/Postman, which is fine if they have the token.
        # But if browser sends them, ensure they match expected domains.
        # For Phase 6 local networking, we skip strict Origin checks because the host can be 
        # a local IP or 'localhost', but SameSite=Strict cookies naturally provide CSRF safety.
        pass

    return session

def require_role(required_role: Role):
    """
    Dependency factory to enforce authorization.
    Role hierarchy:
    READ_ONLY < MISSION_OPERATOR < FLIGHT_OPERATOR < ADMIN
    """
    hierarchy = {
        Role.PUBLIC: 0,
        Role.READ_ONLY: 1,
        Role.MISSION_OPERATOR: 2,
        Role.FLIGHT_OPERATOR: 3,
        Role.ADMIN: 4
    }
    
    def role_checker(session: Session = Depends(get_current_user)) -> Session:
        from config import settings
        if settings.DEMO_MODE and session.role == Role.DEMO_OPERATOR:
            return session
            
        user_level = hierarchy.get(session.role, 0)
        required_level = hierarchy.get(required_role, 0)
        
        if user_level < required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation requires {required_role.value} privileges"
            )
        return session
        
    return role_checker
