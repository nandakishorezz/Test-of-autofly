import logging
import threading
import time
from typing import Protocol, Tuple, Optional, List, Dict, Any

from config import settings
from mavlink.connection import connection, drone_state
from mavlink.commands import MAVLinkCommands
from mavlink.health import HealthChecker
from mavlink.mission_upload import MissionUploader
from services.connection_service import connection_service

logger = logging.getLogger(__name__)

class AgentServiceProtocol(Protocol):
    def connect(self) -> str: ...
    def disconnect(self) -> None: ...
    
    def check_arm_ready(self) -> Tuple[bool, str]: ...
    def check_auto_ready(self) -> Tuple[bool, str]: ...
    def check_connected(self) -> Tuple[bool, str]: ...
    
    def arm(self) -> bool: ...
    def disarm(self) -> bool: ...
    def start_mission(self) -> bool: ...
    def pause_mission(self) -> bool: ...
    def resume_mission(self) -> bool: ...
    def rtl(self) -> bool: ...
    def land(self) -> bool: ...
    def emergency_stop(self) -> bool: ...
    
    def upload_mission(self, mission: Any) -> None: ...
    def verify_mission(self, mission: Any) -> Tuple[bool, str]: ...
    def clear_mission(self) -> None: ...
    
    def on_mission_started(self, filename: str, mission_data: Optional[Dict[str, Any]]) -> None: ...


class RealAgentService(AgentServiceProtocol):
    """Passes all commands through to the physical hardware."""
    def __init__(self):
        self._cmds = MAVLinkCommands(connection)
        self._health = HealthChecker()
        
    def connect(self) -> str:
        return connection_service.connect()
        
    def disconnect(self) -> None:
        connection_service.disconnect()

    def check_arm_ready(self) -> Tuple[bool, str]:
        check = self._health.check_arm_ready(drone_state)
        return bool(check), check.failure_message() if not check else ""

    def check_auto_ready(self) -> Tuple[bool, str]:
        check = self._health.check_auto_ready(drone_state)
        return bool(check), check.failure_message() if not check else ""

    def check_connected(self) -> Tuple[bool, str]:
        check = self._health.check_connected(drone_state)
        return bool(check), check.failure_message() if not check else ""

    def arm(self) -> bool:
        return self._cmds.arm()

    def disarm(self) -> bool:
        return self._cmds.disarm()

    def start_mission(self) -> bool:
        return self._cmds.start_auto()

    def pause_mission(self) -> bool:
        return self._cmds.pause()

    def resume_mission(self) -> bool:
        return self._cmds.resume()

    def rtl(self) -> bool:
        return self._cmds.rtl()

    def land(self) -> bool:
        return self._cmds.land()

    def emergency_stop(self) -> bool:
        self._cmds.emergency_stop()
        return True

    def upload_mission(self, mission: Any) -> None:
        MissionUploader(connection).upload_mission(mission)

    def verify_mission(self, mission: Any) -> Tuple[bool, str]:
        return MissionUploader(connection).verify_mission(mission)

    def clear_mission(self) -> None:
        MissionUploader(connection).clear_mission()

    def on_mission_started(self, filename: str, mission_data: Optional[Dict[str, Any]]) -> None:
        mission_runner.on_mission_started(filename, mission_data)


class DemoAgentService(AgentServiceProtocol):
    """
    Simulation service with ZERO references to physical command execution.
    Mocks MAVLink commands and injects simulated telemetry directly into drone_state.
    """
    def __init__(self):
        self._sim_thread = None
        self._sim_running = False
        self._demo_mission_items = []
        self._sim_waypoint_index = 0

    def connect(self) -> str:
        if drone_state.connected:
            raise RuntimeError("Already connected (Demo).")
        drone_state.update(connected=True)
        # Mock initial telemetry
        drone_state.update(
            gps_ok=True,
            gps_satellites=12,
            gps_fix=3,
            voltage=24.5,
            battery_percent=95,
            mode="GUIDED",
            armed=False,
            lat=-35.363261,
            lon=149.165230,
            alt=0.0,
            rel_alt=0.0,
            heading=0.0,
            speed=0.0
        )
        return "demo://simulation"

    def disconnect(self) -> None:
        drone_state.update(connected=False, armed=False)
        self._stop_sim()

    def check_arm_ready(self) -> Tuple[bool, str]:
        if not drone_state.connected:
            return False, "Not connected"
        if not drone_state.mission_uploaded:
            return False, "No mission loaded"
        return True, ""

    def check_auto_ready(self) -> Tuple[bool, str]:
        if not drone_state.armed:
            return False, "Not armed"
        return True, ""

    def check_connected(self) -> Tuple[bool, str]:
        return drone_state.connected, "" if drone_state.connected else "Not connected"

    def arm(self) -> bool:
        logger.info("[DEMO] Arming drone")
        drone_state.update(armed=True, mode="GUIDED")
        return True

    def disarm(self) -> bool:
        logger.info("[DEMO] Disarming drone")
        drone_state.update(armed=False)
        self._stop_sim()
        return True

    def start_mission(self) -> bool:
        logger.info("[DEMO] Starting mission")
        drone_state.update(mode="AUTO")
        self._start_sim()
        return True

    def pause_mission(self) -> bool:
        logger.info("[DEMO] Pausing mission")
        drone_state.update(mode="LOITER")
        self._stop_sim()
        return True

    def resume_mission(self) -> bool:
        logger.info("[DEMO] Resuming mission")
        drone_state.update(mode="AUTO")
        self._start_sim()
        return True

    def rtl(self) -> bool:
        logger.info("[DEMO] RTL")
        drone_state.update(mode="RTL")
        # In a real sim, it would fly back. Here we just disarm after a bit.
        def mock_land():
            time.sleep(3)
            drone_state.update(armed=False, mode="GUIDED")
        threading.Thread(target=mock_land, daemon=True).start()
        return True

    def land(self) -> bool:
        logger.info("[DEMO] Land")
        drone_state.update(mode="LAND")
        def mock_land():
            time.sleep(3)
            drone_state.update(armed=False, mode="GUIDED")
        threading.Thread(target=mock_land, daemon=True).start()
        return True

    def emergency_stop(self) -> bool:
        logger.info("[DEMO] EMERGENCY STOP")
        drone_state.update(armed=False, mode="GUIDED")
        self._stop_sim()
        return True

    def upload_mission(self, mission: Any) -> None:
        logger.info("[DEMO] Uploaded %d mission items", mission.waypoint_count)
        self._demo_mission_items = mission.to_mavlink_items() if hasattr(mission, 'to_mavlink_items') else getattr(mission, 'items', [])
        self._sim_waypoint_index = 0
        drone_state.update(mission_uploaded=True, waypoint_count=mission.waypoint_count)

    def verify_mission(self, mission: Any) -> Tuple[bool, str]:
        logger.info("[DEMO] Mission verification passed (simulated)")
        return True, ""

    def clear_mission(self) -> None:
        logger.info("[DEMO] Cleared mission")
        self._demo_mission_items = []
        drone_state.update(mission_uploaded=False, waypoint_count=0)

    def on_mission_started(self, filename: str, mission_data: Optional[Dict[str, Any]]) -> None:
        logger.info("[DEMO] Mission automation started (MOCK)")
        # Do not call real mission runner.

    def _start_sim(self):
        if self._sim_running:
            return
        self._sim_running = True
        self._sim_thread = threading.Thread(target=self._sim_loop, daemon=True)
        self._sim_thread.start()

    def _stop_sim(self):
        self._sim_running = False

    def _sim_loop(self):
        import math
        logger.info("[DEMO] Sim loop started")
        
        while self._sim_running and drone_state.armed and drone_state.mode == "AUTO":
            if self._sim_waypoint_index >= len(self._demo_mission_items):
                # Mission complete
                drone_state.update(mode="RTL")
                time.sleep(2)
                drone_state.update(armed=False, mode="GUIDED")
                break
                
            # Very basic waypoint progression
            item = self._demo_mission_items[self._sim_waypoint_index]
            command = item.get("command")
            
            # Nav Waypoint (16), takeoff (22), loiter, etc.
            if command in (16, 22):
                target_lat = item.get("x", 0) # param5 is x/lat in some schemas? Actually usually x is lat, y is lon
                target_lon = item.get("y", 0)
                target_alt = item.get("z", 0)
                
                # Snap to it (a real sim would interpolate, but snap is okay for basic UI feedback)
                if target_lat != 0 and target_lon != 0:
                    drone_state.update(
                        lat=target_lat,
                        lon=target_lon,
                        rel_alt=target_alt,
                        mission_current_seq=self._sim_waypoint_index
                    )
            
            time.sleep(1) # mock travel time
            self._sim_waypoint_index += 1
            
        logger.info("[DEMO] Sim loop ended")


_real_agent = RealAgentService()
_demo_agent = DemoAgentService()

def get_agent_service() -> AgentServiceProtocol:
    if settings.DEMO_MODE:
        return _demo_agent
    return _real_agent
