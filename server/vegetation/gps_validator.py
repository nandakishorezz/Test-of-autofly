import math
import numpy as np
from typing import Tuple, List

from config import settings
from vegetation.mission_session_context import CompletedTrack
from vegetation.camera_projection import project_observation
from vegetation.inspection_target import InspectionTarget, GPSValidationRecord


def _compute_confidence(track: CompletedTrack) -> float:
    """Compute projection confidence (Quality Score).
    
    Similar to AnomalyBuilder but focused on projection quality:
    - Frames visible (stability)
    - Best observation distance from center
    - Best observation projection error
    """
    conf_frames = min(1.0, track.frames_visible / settings.ANOMALY_CONF_MAX_FRAMES)
    
    if track.best_observation:
        dist = track.best_observation.distance_from_image_center
        conf_dist = max(0.0, 1.0 - (dist / settings.ANOMALY_CONF_MAX_DIST_PX))
        
        # Penalize high altitude and off-nadir pitch via projection_math estimate_error
        # We can just use the estimated_error_m from the projection result if it was projected.
        # But we'll do a simpler penalty here.
        alt = track.best_observation.altitude
        pitch = track.best_observation.camera_mount_angle
        # nadir is -90. If pitch is -45, penalty increases.
        pitch_penalty = max(0.0, min(1.0, abs(-90 - pitch) / 45.0)) 
        
        conf_dist = conf_dist * (1.0 - (pitch_penalty * 0.5))
        
    else:
        conf_dist = 0.0
        
    confidence = (conf_frames * 0.5) + (conf_dist * 0.5)
    return round(float(min(1.0, max(0.0, confidence))), 4)


def _compute_covariance_ellipse(lat_lon_points: List[Tuple[float, float]]) -> dict:
    """Compute the 95% confidence Covariance Ellipse for a set of WGS84 points.
    
    Converts points to local ENU (meters) relative to the mean, computes the
    covariance matrix, and finds the axes.
    """
    if len(lat_lon_points) < 2:
        return {"major_axis_m": 0.0, "minor_axis_m": 0.0, "angle_deg": 0.0}
        
    # 1. Find mean lat/lon
    mean_lat = sum(p[0] for p in lat_lon_points) / len(lat_lon_points)
    mean_lon = sum(p[1] for p in lat_lon_points) / len(lat_lon_points)
    
    # 2. Convert to meters (Local ENU approximation)
    R_EARTH = 6378137.0
    cos_lat = math.cos(math.radians(mean_lat))
    
    enu_points = []
    for lat, lon in lat_lon_points:
        d_lat = math.radians(lat - mean_lat)
        d_lon = math.radians(lon - mean_lon)
        north = d_lat * R_EARTH
        east = d_lon * R_EARTH * cos_lat
        enu_points.append([east, north])
        
    pts = np.array(enu_points)
    
    # 3. Covariance Matrix
    cov = np.cov(pts, rowvar=False)
    
    # Handle single point or collinear points causing singular cov
    if np.isnan(cov).any() or cov.ndim < 2:
        return {"major_axis_m": 0.0, "minor_axis_m": 0.0, "angle_deg": 0.0}
        
    # 4. Eigenvalues and Eigenvectors
    eigvals, eigvecs = np.linalg.eigh(cov)
    
    # Sort eigenvalues descending
    order = eigvals.argsort()[::-1]
    eigvals = eigvals[order]
    eigvecs = eigvecs[:, order]
    
    # 5. 95% Confidence scale factor (Chi-square with 2 DOF, 95% = 5.991)
    scale = math.sqrt(5.991)
    
    major = max(0.0, float(scale * math.sqrt(max(0, eigvals[0]))))
    minor = max(0.0, float(scale * math.sqrt(max(0, eigvals[1]))))
    
    # Angle in degrees
    angle_rad = math.atan2(eigvecs[1, 0], eigvecs[0, 0])
    angle_deg = math.degrees(angle_rad)
    
    return {
        "major_axis_m": round(major, 2),
        "minor_axis_m": round(minor, 2),
        "angle_deg": round(angle_deg, 2)
    }


class GPSValidator:
    """Validates tracked regions to produce Inspection Targets."""
    
    @staticmethod
    def validate(track: CompletedTrack) -> Tuple[InspectionTarget, GPSValidationRecord]:
        
        observations_data = []
        projected_points = []
        
        # 1. Project every observation in the history
        for obs in track.observation_history:
            proj = project_observation(obs)
            observations_data.append({
                "frame_uuid": obs.frame_uuid,
                "timestamp": obs.timestamp,
                "centroid": obs.centroid,
                "drone_gps": {"lat": obs.latitude, "lon": obs.longitude, "alt": obs.altitude},
                "drone_attitude": {"heading": obs.heading, "yaw": obs.yaw, "pitch": obs.camera_mount_angle},
                "projected_gps": {"lat": proj.latitude, "lon": proj.longitude},
                "ground_offset_m": {"east": proj.ground_offset_x_m, "north": proj.ground_offset_y_m},
                "distance_from_center": obs.distance_from_image_center,
                "projection_error_m": proj.estimated_error_m
            })
            projected_points.append((proj.latitude, proj.longitude))
            
        # 2. Compute Target GPS (Mean of projections)
        if projected_points:
            final_lat = sum(p[0] for p in projected_points) / len(projected_points)
            final_lon = sum(p[1] for p in projected_points) / len(projected_points)
        else:
            # Fallback if history is empty for some reason
            final_lat = track.projection.latitude if track.projection else 0.0
            final_lon = track.projection.longitude if track.projection else 0.0
            projected_points = [(final_lat, final_lon)]
            
        final_gps = {"lat": round(final_lat, 7), "lon": round(final_lon, 7)}
        
        # 3. Covariance Ellipse
        ellipse = _compute_covariance_ellipse(projected_points)
        
        # 4. Confidence and Severity
        confidence = _compute_confidence(track)
        
        # Determine Severity String based on mean_vari (Simplified for UI display)
        if track.mean_vari > 0.4:
            severity_str = "Critical"
        elif track.mean_vari > 0.2:
            severity_str = "High"
        elif track.mean_vari > 0.0:
            severity_str = "Moderate"
        else:
            severity_str = "Low"
            
        # 5. Build Target
        first_seen = track.observation_history[0].timestamp if track.observation_history else 0.0
        last_seen = track.observation_history[-1].timestamp if track.observation_history else 0.0
        
        target = InspectionTarget(
            target_id=track.track_id,
            centroid=track.best_observation.centroid if track.best_observation else (0.0, 0.0),
            mean_vari=round(track.mean_vari, 4),
            severity=severity_str,
            first_seen=first_seen,
            last_seen=last_seen,
            track_length=track.history_length,
            projection_confidence=round(confidence * 100, 1),
            final_gps=final_gps,
            confidence_ellipse=ellipse,
            best_observation=track.best_observation
        )
        
        record = GPSValidationRecord(
            target_id=track.track_id,
            observations=observations_data,
            final_target=target
        )
        
        return target, record
