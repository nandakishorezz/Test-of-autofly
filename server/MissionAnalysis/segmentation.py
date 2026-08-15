import numpy as np
from vegetation.segmentation import SegmentationEngine

class SegmentationStage:
    """Offline wrapper for the FastSCNN Segmentation model."""
    
    def __init__(self):
        self._engine = SegmentationEngine()
        
    def segment(self, bgr_image: np.ndarray) -> np.ndarray:
        """
        Runs FastSCNN segmentation.
        Returns the vegetation mask (uint8).
        """
        fastscnn_mask, _ = self._engine.predict(bgr_image)
        return fastscnn_mask
