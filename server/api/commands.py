"""
API routes for flight commands.

Every command validates drone state before issuing the MAVLink command.
Responses include clear failure reasons so the UI can surface them to the user.
"""
import logging
from fastapi import Depends, APIRouter
from api.dependencies.auth import require_role
from api.dependencies.policy import require_command_policy
from services.auth_service import Role
from services.agent_service import get_agent_service
from models.mission import ApiResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["commands"])


def _ok(message: str) -> ApiResponse:
    return ApiResponse(success=True, message=message)


def _fail(message: str) -> ApiResponse:
    logger.warning("Command rejected: %s", message)
    return ApiResponse(success=False, message=message)


@router.post("/arm", response_model=ApiResponse, dependencies=[Depends(require_command_policy("arm"))])
async def arm() -> ApiResponse:
    from services.diagnostics_service import diagnostics_service
    from models.diagnostics import DiagnosticStatus
    
    storage_status = diagnostics_service.get_storage_status()
    if storage_status.status == DiagnosticStatus.CRITICAL:
        return _fail("ARM rejected: insufficient local storage.")
        
    ready, reason = get_agent_service().check_arm_ready()
    if not ready:
        return _fail(f"ARM blocked — {reason}")
    try:
        if not get_agent_service().arm():
            return _fail("ARM command rejected by vehicle.")
        return _ok("Drone armed successfully.")
    except Exception as exc:
        logger.exception("ARM error.")
        return _fail(str(exc))


@router.post("/disarm", response_model=ApiResponse, dependencies=[Depends(require_command_policy("disarm"))])
async def disarm() -> ApiResponse:
    ready, reason = get_agent_service().check_connected()
    if not ready:
        return _fail(reason)
    try:
        if not get_agent_service().disarm():
            return _fail("DISARM command rejected by vehicle.")
        return _ok("Drone disarmed.")
    except Exception as exc:
        logger.exception("DISARM error.")
        return _fail(str(exc))


@router.post("/start", response_model=ApiResponse, dependencies=[Depends(require_command_policy("mission_start"))])
async def start_mission() -> ApiResponse:
    ready, reason = get_agent_service().check_auto_ready()
    if not ready:
        return _fail(f"START blocked — {reason}")
    try:
        if not get_agent_service().start_mission():
            return _fail("Mode change to AUTO rejected by vehicle.")
        # Mission automation: recording + waypoint photos + telemetry logging.
        # A failure here must never abort the flight that just started.
        try:
            from services.mission_service import mission_service
            mission = mission_service.current_mission
            get_agent_service().on_mission_started(
                mission.filename if mission else "",
                mission.model_dump() if mission else None,
            )
        except Exception:
            logger.exception("Mission automation failed to start — flight continues.")
        return _ok("Mission started in AUTO mode.")
    except Exception as exc:
        logger.exception("START error.")
        return _fail(str(exc))


@router.post("/pause", response_model=ApiResponse, dependencies=[Depends(require_command_policy("mode_change"))])
async def pause_mission() -> ApiResponse:
    ready, reason = get_agent_service().check_connected()
    if not ready:
        return _fail(reason)
    try:
        if not get_agent_service().pause_mission():
            return _fail("LOITER mode change rejected.")
        return _ok("Mission paused (LOITER).")
    except Exception as exc:
        logger.exception("PAUSE error.")
        return _fail(str(exc))


@router.post("/resume", response_model=ApiResponse, dependencies=[Depends(require_command_policy("mode_change"))])
async def resume_mission() -> ApiResponse:
    ready, reason = get_agent_service().check_connected()
    if not ready:
        return _fail(reason)
    try:
        if not get_agent_service().resume_mission():
            return _fail("AUTO mode change rejected.")
        return _ok("Mission resumed in AUTO mode.")
    except Exception as exc:
        logger.exception("RESUME error.")
        return _fail(str(exc))


@router.post("/rtl", response_model=ApiResponse, dependencies=[Depends(require_command_policy("rtl"))])
async def return_to_launch() -> ApiResponse:
    ready, reason = get_agent_service().check_connected()
    if not ready:
        return _fail(reason)
    try:
        if not get_agent_service().rtl():
            return _fail("RTL mode change rejected.")
        return _ok("Return to Launch initiated.")
    except Exception as exc:
        logger.exception("RTL error.")
        return _fail(str(exc))


@router.post("/land", response_model=ApiResponse, dependencies=[Depends(require_command_policy("land"))])
async def land() -> ApiResponse:
    ready, reason = get_agent_service().check_connected()
    if not ready:
        return _fail(reason)
    try:
        if not get_agent_service().land():
            return _fail("LAND mode change rejected.")
        return _ok("Landing initiated.")
    except Exception as exc:
        logger.exception("LAND error.")
        return _fail(str(exc))


@router.post("/emergency_stop", response_model=ApiResponse, dependencies=[Depends(require_command_policy("emergency_stop"))])
async def emergency_stop() -> ApiResponse:
    """Force-disarm immediately. No safety checks — this is intentionally unconditional."""
    logger.critical("EMERGENCY STOP requested via API.")
    try:
        get_agent_service().emergency_stop()
        return _ok("EMERGENCY STOP executed. Drone force-disarmed.")
    except Exception as exc:
        logger.exception("EMERGENCY STOP error.")
        return _fail(str(exc))

