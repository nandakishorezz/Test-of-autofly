import math
import cv2
import numpy as np
from typing import List, Dict, Any

from config import settings
from vegetation.vari_processor import VARIProcessor
from vegetation.threshold_processor import ThresholdProcessor
from vegetation.morphology_processor import MorphologyProcessor

class StressDetector:
    """Applies VARI, thresholding, and morphology to find stressed regions offline."""
    
    def __init__(self):
        self._vari = VARIProcessor()
        self._threshold = ThresholdProcessor()
        self._morphology = MorphologyProcessor()
        
    def detect(self, bgr_image: np.ndarray, veg_mask: np.ndarray, image_name: str) -> List[Dict[str, Any]]:
        """
        Runs the stress detection pipeline and returns region statistics.
        Does NOT rely on live telemetry components.
        """
        # Apply the vegetation mask (everything except vegetation becomes black)
        masked_image = cv2.bitwise_and(bgr_image, bgr_image, mask=veg_mask)
        
        # Run VARI on the masked image
        vari_map = self._vari.process(masked_image)
        
        # Run Threshold
        binary_mask = self._threshold.process(vari_map, config=None)
        
        # Run Morphology
        cleaned_mask = self._morphology.process(binary_mask, config=None)
        
        # Connected Components
        num_labels, label_map, stats, _ = cv2.connectedComponentsWithStats(
            cleaned_mask, connectivity=8, ltype=cv2.CV_32S
        )
        
        detections = []
        frame_h, frame_w = cleaned_mask.shape
        frame_area = float(frame_h * frame_w)
        
        min_px = settings.REGION_MIN_PIXEL_COUNT
        max_px = settings.REGION_MAX_PIXEL_COUNT
        max_area_frac = settings.REGION_MAX_AREA_FRACTION
        min_circ = settings.REGION_MIN_CIRCULARITY
        margin = settings.REGION_BORDER_MARGIN_PX
        
        region_id_counter = 1
        
        for label in range(1, num_labels):
            pixel_count = int(stats[label, cv2.CC_STAT_AREA])
            
            if pixel_count < min_px:
                continue
            if max_px > 0 and pixel_count > max_px:
                continue
                
            x = int(stats[label, cv2.CC_STAT_LEFT])
            y = int(stats[label, cv2.CC_STAT_TOP])
            w = int(stats[label, cv2.CC_STAT_WIDTH])
            h = int(stats[label, cv2.CC_STAT_HEIGHT])
            
            if x < margin or y < margin or (x + w) > (frame_w - margin) or (y + h) > (frame_h - margin):
                continue
                
            blob_mask = (label_map == label).astype(np.uint8) * 255
            contours, _ = cv2.findContours(blob_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not contours:
                continue
                
            contour = max(contours, key=cv2.contourArea)
            area = float(cv2.contourArea(contour))
            
            if area / frame_area > max_area_frac:
                continue
                
            perimeter = float(cv2.arcLength(contour, True))
            circularity = (4.0 * math.pi * area) / (perimeter * perimeter) if perimeter > 0 else 0.0
            
            if circularity < min_circ:
                continue
                
            # Centroid
            M = cv2.moments(contour)
            if M["m00"] != 0.0:
                cx = M["m10"] / M["m00"]
                cy = M["m01"] / M["m00"]
            else:
                cx = x + w / 2.0
                cy = y + h / 2.0
                
            # Severity (mean VARI inside blob)
            region_pixels = vari_map[blob_mask == 255]
            mean_vari = float(np.mean(region_pixels)) if region_pixels.size > 0 else 0.0
            
            detections.append({
                "id": region_id_counter,
                "image": image_name,
                "centroid": [round(cx, 2), round(cy, 2)],
                "bbox": [x, y, x + w, y + h],
                "area_px": pixel_count,
                "severity": round(mean_vari, 6)
            })
            region_id_counter += 1
            
        # Also return intermediates for the verification images
        return detections, {
            "fastscnn_mask": veg_mask,
            "vari_map": vari_map,
            "binary_mask": binary_mask,
            "cleaned_mask": cleaned_mask
        }
