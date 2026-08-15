from typing import List, Tuple, Optional
from vegetation.best_observation import BestObservation
from vegetation.projection_result import ProjectionResult
from vegetation import camera_projection
from models.mission_package import MissionPackage

class ObservationProjector:
    """Handles projection of BestObservations to ground coordinates and telemetry validation."""
    
    @staticmethod
    def is_telemetry_valid(pkg: MissionPackage) -> Tuple[bool, str]:
        """
        Validates the overall mission telemetry to ensure it is not static.
        Checks number of unique GPS coords and movement distance.
        Returns:
            (is_valid, reason)
        """
        if not pkg.metadata:
            return False, "No metadata available"
            
        unique_coords = set()
        lats = []
        lons = []
        for meta in pkg.metadata.values():
            unique_coords.add((meta.latitude, meta.longitude))
            lats.append(meta.latitude)
            lons.append(meta.longitude)
            
        if len(unique_coords) <= 1:
            return False, "Telemetry appears static (only one unique GPS coordinate found)."
            
        # Basic movement distance check (min/max diff)
        lat_diff = max(lats) - min(lats)
        lon_diff = max(lons) - min(lons)
        
        # Approximate check for some movement (e.g., > 1e-6 degrees)
        if lat_diff < 1e-6 and lon_diff < 1e-6:
            return False, "Telemetry shows almost no movement."
            
        # We could also check timestamp progression, but MissionValidator handles that.
        
        return True, "Valid"
        
    @staticmethod
    def project(observation: BestObservation) -> Optional[ProjectionResult]:
        """
        Projects a single observation.
        Validates heading, gps, and altitude before projecting.
        Returns None if the projection cannot be trusted.
        """
        if observation.heading is None:
            return None
        if observation.latitude == 0.0 and observation.longitude == 0.0:
            return None
        if observation.altitude < 1.0:
            # Too low for reliable projection or missing altitude
            return None
            
        # Use existing camera projection
        return camera_projection.project_observation(observation)
