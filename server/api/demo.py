from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel

from config import settings
from services.auth_service import auth_service

router = APIRouter(prefix="/demo", tags=["Demo"])

class DemoStatusResponse(BaseModel):
    mode: str
    hardware_connected: bool
    allowed: bool

@router.get("/status", response_model=DemoStatusResponse)
def get_status():
    return DemoStatusResponse(
        mode="DEMO" if settings.DEMO_MODE else "REAL",
        hardware_connected=not settings.DEMO_MODE,
        allowed=settings.ALLOW_DEMO_MODE
    )

@router.post("/enable")
def enable_demo_mode(response: Response):
    """
    Enables Demo Mode (Simulation Mode).
    Cannot be enabled on Linux physical deployments.
    """
    if not settings.ALLOW_DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo Mode is not permitted on this physical deployment."
        )
        
    settings.DEMO_MODE = True
    settings.MISSIONS_DIR = settings.MISSIONS_DIR.parent / "demo"
    settings.UPLOAD_DIR = settings.UPLOAD_DIR.parent / "demo"
    
    settings.MISSIONS_DIR.mkdir(parents=True, exist_ok=True)
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    
    # Create isolated DEMO session
    access_token = auth_service.create_demo_session()
    
    # Set the standard auth cookie so the frontend works normally
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        max_age=3600 * 24, # 24 hours
        secure=False  # Allow local HTTP
    )
    
    return {"status": "success", "message": "Demo Mode activated. Hardware is fully isolated.", "access_token": access_token}
