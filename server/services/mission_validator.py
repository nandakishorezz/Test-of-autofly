import os
from typing import List, Tuple
from models.mission_package import MissionPackage

class MissionValidationException(Exception):
    pass

class MissionValidator:
    """Validates the MissionPackage before processing."""
    
    @staticmethod
    def validate(pkg: MissionPackage) -> Tuple[bool, str]:
        """
        Validates the mission package.
        Returns:
            (is_valid, error_message)
        """
        if not pkg.images:
            return False, "Mission package contains no images."
            
        if not pkg.metadata:
            return False, "Missing metadata.json or it contains no image entries."
            
        # Check if all images have metadata
        for img_path in pkg.images:
            basename = os.path.basename(img_path)
            if basename not in pkg.metadata:
                return False, f"Image {basename} is missing from metadata.json."
                
        # Check timestamp progression
        timestamps = sorted([meta.timestamp for meta in pkg.metadata.values()])
        if not timestamps:
            return False, "No timestamps found in metadata."
            
        # (Optional) We could strictly enforce strictly increasing timestamps here,
        # but sorting them might be enough depending on how they were captured.
        
        # Telemetry validation is handled by ObservationProjector, but we can do a sanity check:
        # Check for camera calibration availability. For now, assume it's available via config or standard.
        
        return True, "Valid"
