from fastapi import APIRouter, Depends
from models.diagnostics import SystemDiagnostics
from services.diagnostics_service import diagnostics_service
from api.dependencies.auth import require_role
from services.auth_service import Role

router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])

@router.get("", response_model=SystemDiagnostics)
def get_diagnostics(_=Depends(require_role(Role.READ_ONLY))):
    """
    Returns a unified diagnostic snapshot of all subsystem states.
    Strictly read-only. Aggregates state in a non-blocking manner.
    """
    return diagnostics_service.get_system_diagnostics()
