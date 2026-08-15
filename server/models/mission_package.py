from pydantic import BaseModel
from typing import Dict, Any, List, Optional

class ImageMetadata(BaseModel):
    filename: str
    timestamp: float
    latitude: float
    longitude: float
    altitude_rel: float
    heading_deg: Optional[float] = None
    camera_orientation_deg: Optional[float] = None
    yaw_deg: Optional[float] = None
    ground_speed_ms: Optional[float] = None
    mission_progress: Optional[float] = 0.0
    waypoint_index: Optional[int] = 0

class MissionPackage(BaseModel):
    """Strongly typed model representing an uploaded Mission Package."""
    images: List[str]  # Absolute paths to extracted image files
    metadata: Dict[str, ImageMetadata]  # Keyed by filename
    telemetry: List[Dict[str, Any]] = []
    frame_sync: List[Dict[str, Any]] = []
    mission: Dict[str, Any] = {}
    temp_dir: str  # Path where the package was extracted
