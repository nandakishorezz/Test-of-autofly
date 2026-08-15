from abc import ABC, abstractmethod
from typing import List, Dict, Any
import math

def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6378137.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (math.sin(dphi / 2.0) ** 2 +
         math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c

class RouteOptimizer(ABC):
    @abstractmethod
    def optimize(self, start_pos: tuple[float, float], assets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        pass

class NearestNeighborOptimizer(RouteOptimizer):
    def optimize(self, start_pos: tuple[float, float], assets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not assets:
            return []
            
        unvisited = list(assets)
        route = []
        current_pos = start_pos
        
        while unvisited:
            # Find nearest
            nearest_idx = 0
            min_dist = float('inf')
            
            for i, asset in enumerate(unvisited):
                dist = _haversine_distance(current_pos[0], current_pos[1], asset['lat'], asset['lon'])
                if dist < min_dist:
                    min_dist = dist
                    nearest_idx = i
                    
            # Move to route
            next_asset = unvisited.pop(nearest_idx)
            route.append(next_asset)
            current_pos = (next_asset['lat'], next_asset['lon'])
            
        return route
