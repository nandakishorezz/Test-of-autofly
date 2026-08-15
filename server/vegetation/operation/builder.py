import uuid
from typing import List, Dict, Any

from config import settings
from models.mission import Mission, WaypointItem
from parser.waypoint_parser import _path_distance_m
from vegetation.operation.optimizer import _haversine_distance

class MissionBuilder:
    """Builds sub-missions from an ordered list of assets, respecting Mission Cost boundaries."""
    
    MAX_MISSION_COST = 100.0
    RESERVE_COST = 25.0
    
    @staticmethod
    def calculate_cost(distance_m: float, hover_s: float, camera_shots: int) -> float:
        # Simple heuristic cost model
        travel_cost = (distance_m / 1000.0) * 10.0 # 10 units per km
        hover_cost = hover_s * 0.5 # 0.5 units per second
        camera_cost = camera_shots * 1.0 # 1 unit per shot
        return travel_cost + hover_cost + camera_cost
        
    @staticmethod
    def build_operation_missions(ordered_assets: List[Dict[str, Any]], start_pos: tuple[float, float]) -> List[Dict[str, Any]]:
        missions = []
        current_mission_assets = []
        current_cost = MissionBuilder.RESERVE_COST
        current_pos = start_pos
        
        for asset in ordered_assets:
            # Calculate cost to visit this asset
            dist = _haversine_distance(current_pos[0], current_pos[1], asset['lat'], asset['lon'])
            hover = asset.get('hover_time', 0)
            shots = 1 if asset.get('action') != 'pass_through' else 0
            
            step_cost = MissionBuilder.calculate_cost(dist, hover, shots)
            
            # Distance home to ensure we can return
            dist_home = _haversine_distance(asset['lat'], asset['lon'], start_pos[0], start_pos[1])
            home_cost = MissionBuilder.calculate_cost(dist_home, 0, 0)
            
            if current_cost + step_cost + home_cost > MissionBuilder.MAX_MISSION_COST:
                # Close out current mission
                missions.append(MissionBuilder._finalize_mission(current_mission_assets, start_pos))
                # Start new mission
                current_mission_assets = []
                current_cost = MissionBuilder.RESERVE_COST
                current_pos = start_pos
                
                # Recalculate dist from home
                dist = _haversine_distance(current_pos[0], current_pos[1], asset['lat'], asset['lon'])
                step_cost = MissionBuilder.calculate_cost(dist, hover, shots)
                
            current_cost += step_cost
            current_mission_assets.append(asset)
            current_pos = (asset['lat'], asset['lon'])
            
        if current_mission_assets:
            missions.append(MissionBuilder._finalize_mission(current_mission_assets, start_pos))
            
        return missions
        
    @staticmethod
    def _finalize_mission(assets: List[Dict[str, Any]], start_pos: tuple[float, float]) -> Dict[str, Any]:
        """Creates the waypoints list (mimicking MAVLink items) and computes estimates."""
        
        # We will build standard WaypointItems
        waypoints = []
        
        # 0: Home
        waypoints.append(WaypointItem(
            index=0, current=True, frame=0, command=16, # WAYPOINT
            param1=0, param2=0, param3=0, param4=0,
            latitude=start_pos[0], longitude=start_pos[1], altitude=0, autocontinue=True
        ))
        
        # Takeoff
        waypoints.append(WaypointItem(
            index=1, current=False, frame=3, command=22, # TAKEOFF
            param1=0, param2=0, param3=0, param4=0,
            latitude=start_pos[0], longitude=start_pos[1], altitude=20.0, autocontinue=True
        ))
        
        # Speed
        waypoints.append(WaypointItem(
            index=2, current=False, frame=3, command=178, # DO_CHANGE_SPEED
            param1=1.0, param2=5.0, param3=0, param4=0,
            latitude=0, longitude=0, altitude=0, autocontinue=True
        ))
        
        total_dist = 0
        current_pos = start_pos
        
        for i, asset in enumerate(assets):
            action = asset.get('action', 'hover_capture')
            hover = asset.get('hover_time', 0)
            alt = asset.get('altitude', 20.0)
            
            cmd = 19 if action != 'pass_through' and hover > 0 else 16 # LOITER_TIME or WAYPOINT
            
            waypoints.append(WaypointItem(
                index=len(waypoints), current=False, frame=3, command=cmd,
                param1=hover if cmd == 19 else 0, param2=2.0, param3=0, param4=0,
                latitude=asset['lat'], longitude=asset['lon'], altitude=alt, autocontinue=True
            ))
            
            dist = _haversine_distance(current_pos[0], current_pos[1], asset['lat'], asset['lon'])
            total_dist += dist
            current_pos = (asset['lat'], asset['lon'])
            
            # Attach meta for frontend
            waypoints[-1].is_capture_point = (cmd == 19)
            # We can't attach dicts to WaypointItem easily, but we map it back later
            
        # RTL
        waypoints.append(WaypointItem(
            index=len(waypoints), current=False, frame=3, command=20, # RTL
            param1=0, param2=0, param3=0, param4=0,
            latitude=0, longitude=0, altitude=0, autocontinue=True
        ))
        
        dist_home = _haversine_distance(current_pos[0], current_pos[1], start_pos[0], start_pos[1])
        total_dist += dist_home
        
        duration_s = total_dist / 5.0
        consumed_mah = (duration_s / 3600.0) * settings.CRUISE_CURRENT_AMPS * 1000.0
        battery_pct = min((consumed_mah / settings.DEFAULT_BATTERY_CAPACITY_MAH) * 100.0, 100.0)
        
        mission_id = str(uuid.uuid4())
        
        m = Mission(
            filename=f"mission_{mission_id}.plan",
            source_format="manual",
            waypoint_count=len(waypoints),
            nav_waypoints=len(assets) + 1,
            total_distance_m=round(total_dist, 1),
            total_distance_km=round(total_dist / 1000.0, 3),
            estimated_duration_minutes=round(duration_s / 60.0, 1),
            estimated_battery_percent=round(battery_pct, 1),
            min_altitude_m=20.0,
            max_altitude_m=20.0,
            waypoints=waypoints
        )
        
        return {
            "mission_id": mission_id,
            "mission_model": m,
            "assets_visited": assets,
            "battery_used": round(battery_pct, 1)
        }
