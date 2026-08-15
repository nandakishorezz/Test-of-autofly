from typing import List, Dict, Any
from models.mission import Mission
from vegetation.operation.optimizer import _haversine_distance

class MissionValidationError(Exception):
    pass

class MissionValidator:
    """Validates missions before they can be exported or approved."""

    @staticmethod
    def validate(mission: Mission) -> bool:
        if not mission.waypoints:
            raise MissionValidationError("Mission has no waypoints.")
            
        has_rtl = False
        for i, wp in enumerate(mission.waypoints):
            if wp.command == 20: # RTL
                has_rtl = True
                
            if wp.command in (16, 19, 22) and wp.altitude > 500: # WAYPOINT, LOITER_TIME, TAKEOFF
                raise MissionValidationError(f"Impossible altitude {wp.altitude}m at waypoint {i}")
                
            # Check spacing with previous (ignore index 0 home and non-spatial commands)
            if i > 1 and wp.command in (16, 19) and mission.waypoints[i-1].command in (16, 19):
                prev = mission.waypoints[i-1]
                dist = _haversine_distance(prev.latitude, prev.longitude, wp.latitude, wp.longitude)
                if dist < 1.0: # 1 meter
                    raise MissionValidationError(f"Waypoints {i-1} and {i} are dangerously close ({round(dist,2)}m) - potential duplicate.")

        if not has_rtl:
            raise MissionValidationError("Mission does not end with RTL (Return To Launch).")
            
        if mission.estimated_battery_percent > 85.0:
            raise MissionValidationError(f"Estimated battery {mission.estimated_battery_percent}% exceeds safe margin.")
            
        return True
