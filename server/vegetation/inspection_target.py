"""Inspection Target — the concise, stable input for mission planning.

This dataclass represents a consolidated, validated GPS target built from a
CompletedTrack. It strips away frame-level and region-level details in favor
of the final projection stability and confidence.
"""

from dataclasses import dataclass
from typing import Dict, Any, List

from vegetation.best_observation import BestObservation

@dataclass
class InspectionTarget:
    target_id: str
    centroid: tuple[float, float]
    mean_vari: float
    severity: str
    first_seen: float
    last_seen: float
    track_length: int
    projection_confidence: float
    final_gps: Dict[str, float]          # {"lat": lat, "lon": lon}
    confidence_ellipse: Dict[str, float] # {"major_axis_m": x, "minor_axis_m": y, "angle_deg": a}
    best_observation: BestObservation
    
    def to_dict(self) -> dict:
        return {
            "target_id": self.target_id,
            "centroid": list(self.centroid),
            "mean_vari": self.mean_vari,
            "severity": self.severity,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "track_length": self.track_length,
            "projection_confidence": self.projection_confidence,
            "final_gps": self.final_gps,
            "confidence_ellipse": self.confidence_ellipse,
            "best_observation_frame": self.best_observation.frame_uuid if self.best_observation else None
        }

@dataclass
class GPSValidationRecord:
    """Detailed engineering diagnostics for GPS Validation."""
    target_id: str
    observations: List[Dict[str, Any]]
    final_target: InspectionTarget
    
    def to_dict(self) -> dict:
        return {
            "target_id": self.target_id,
            "observations": self.observations,
            "final_target": self.final_target.to_dict()
        }
