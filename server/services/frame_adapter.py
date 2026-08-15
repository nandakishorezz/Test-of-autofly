import cv2
import uuid
from typing import Optional
from models.mission_package import ImageMetadata
from vegetation.synchronized_frame import SynchronizedFrame

class FrameAdapter:
    """Converts static image files and metadata into SynchronizedFrames for the VegetationPipeline."""
    
    @staticmethod
    def load_frame(image_path: str, metadata: ImageMetadata, frame_number: int) -> Optional[SynchronizedFrame]:
        """
        Loads an image from disk and bundles it with its telemetry into a SynchronizedFrame.
        Returns None if the image cannot be read.
        """
        image = cv2.imread(image_path)
        if image is None:
            return None
            
        return SynchronizedFrame(
            frame_uuid=str(uuid.uuid4()),
            frame_number=frame_number,
            timestamp=metadata.timestamp,
            image=image,
            lat=metadata.latitude,
            lon=metadata.longitude,
            alt=metadata.altitude_rel,
            heading=metadata.heading_deg or 0.0,
            yaw=metadata.yaw_deg or (metadata.heading_deg or 0.0),
            ground_speed=metadata.ground_speed_ms or 0.0,
            mission_progress=metadata.mission_progress or 0.0,
            waypoint=metadata.waypoint_index or 0
        )
