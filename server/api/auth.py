import logging
from typing import Optional
from fastapi import APIRouter, Cookie, Response, HTTPException, status, Depends, Request
from pydantic import BaseModel

from services.auth_service import auth_service, Role
from api.dependencies.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"])

class PairRequest(BaseModel):
    pin: str
    client_id: Optional[str] = None

class MeResponse(BaseModel):
    client_id: str
    role: Role

@router.post("/pair")
def pair_device(req: PairRequest, request: Request, response: Response):
    """Pairs the first device using the bootstrap PIN."""
    client_ip = request.client.host if request.client else "unknown"
    result = auth_service.pair_device(req.pin, req.client_id, client_ip)
    if not result:
        logger.warning("Failed pairing attempt.")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid PIN or provisioning closed.")
        
    client_id = result["client_id"]
    refresh_token = result["refresh_token"]
    
    # Issue access token immediately
    access_token = auth_service.login_with_refresh(client_id, refresh_token)
    
    _set_cookies(response, client_id, refresh_token, access_token)
    
    return {"message": "Paired successfully", "client_id": client_id, "role": result["role"]}

@router.post("/refresh")
def refresh_session(
    response: Response,
    client_id: Optional[str] = Cookie(None),
    refresh_token: Optional[str] = Cookie(None)
):
    """Uses long-lived refresh token to obtain a short-lived access session."""
    if not client_id or not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")
        
    access_token = auth_service.login_with_refresh(client_id, refresh_token)
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        
    _set_cookies(response, client_id, refresh_token, access_token)
    return {"message": "Session refreshed"}

@router.post("/logout")
def logout(response: Response, access_token: Optional[str] = Cookie(None)):
    if access_token:
        auth_service.logout(access_token)
    
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    response.delete_cookie("client_id")
    return {"message": "Logged out"}

@router.get("/me", response_model=MeResponse)
def get_me(session = Depends(get_current_user)):
    return {"client_id": session.client_id, "role": session.role}

def _set_cookies(response: Response, client_id: str, refresh_token: str, access_token: str):
    # SameSite=Strict and HttpOnly protect against XSS and CSRF
    # Secure=True requires HTTPS (not used locally in Phase 6, but good for future)
    cookie_kwargs = {
        "httponly": True,
        "samesite": "strict",
        "secure": False # Phase 6 specifies local HTTP transport
    }
    
    # Refresh token lives for 1 year
    response.set_cookie(key="refresh_token", value=refresh_token, max_age=31536000, **cookie_kwargs)
    response.set_cookie(key="client_id", value=client_id, max_age=31536000, **cookie_kwargs)
    
    # Access token lives for 1 hour
    response.set_cookie(key="access_token", value=access_token, max_age=3600, **cookie_kwargs)
