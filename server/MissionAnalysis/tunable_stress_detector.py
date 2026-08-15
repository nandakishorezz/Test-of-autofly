import cv2
import math
import numpy as np
from dataclasses import dataclass
from typing import Dict, Any, Tuple
import matplotlib
matplotlib.use('Agg') # Offline rendering
import matplotlib.pyplot as plt

@dataclass
class ThresholdConfig:
    mode: str = "OTSU" # OTSU, ADAPTIVE_MEAN, ADAPTIVE_GAUSSIAN, MANUAL
    manual_value: int = 127
    gaussian_blur_k: int = 0 # 0 means disabled
    median_blur_k: int = 0 # 0 means disabled
    
    min_area: int = 150
    max_area: int = 0
    morph_open_k: int = 5
    morph_close_k: int = 7
    morph_iterations: int = 2
    
    min_circularity: float = 0.05
    min_solidity: float = 0.0
    min_aspect_ratio: float = 0.0
    max_aspect_ratio: float = 999.0
    remove_border: bool = True

class TunableStressDetector:
    """A scientifically tunable version of the stress detection pipeline."""
    
    @staticmethod
    def detect(bgr_image: np.ndarray, veg_mask: np.ndarray, config: ThresholdConfig) -> Tuple[Dict[str, Any], Dict[str, np.ndarray]]:
        # Initialize stats tracking
        stats = {
            "initial_blobs": 0,
            "after_area": 0,
            "after_solidity": 0,
            "after_aspect": 0,
            "final_blobs": 0,
            "veg_pixels": int(np.sum(veg_mask)),
            "stress_pixels": 0,
            "avg_area": 0,
            "max_area": 0,
            "threshold_used": config.manual_value
        }
        
        # 1. Apply Vegetation Mask
        masked_image = cv2.bitwise_and(bgr_image, bgr_image, mask=veg_mask)
        
        # 2. VARI calculation
        b = masked_image[:, :, 0].astype(np.float32)
        g = masked_image[:, :, 1].astype(np.float32)
        r = masked_image[:, :, 2].astype(np.float32)
        
        numerator = g - r
        denominator = g + r - b
        with np.errstate(divide="ignore", invalid="ignore"):
            vari = np.where(denominator != 0.0, numerator / denominator, 0.0)
            
        vari_map = vari.astype(np.float32)
        
        # 3. Thresholding
        vmin = float(np.min(vari_map))
        vmax = float(np.max(vari_map))
        if vmax == vmin:
            normalised_vari = np.zeros_like(vari_map, dtype=np.uint8)
        else:
            normalised_vari = ((vari_map - vmin) / (vmax - vmin) * 255.0).astype(np.uint8)
            
        # Optional blurring before threshold
        pre_thresh = normalised_vari.copy()
        if config.gaussian_blur_k > 0 and config.gaussian_blur_k % 2 == 1:
            pre_thresh = cv2.GaussianBlur(pre_thresh, (config.gaussian_blur_k, config.gaussian_blur_k), 0)
        if config.median_blur_k > 0 and config.median_blur_k % 2 == 1:
            pre_thresh = cv2.medianBlur(pre_thresh, config.median_blur_k)
            
        binary_mask = np.zeros_like(pre_thresh)
        if config.mode == "OTSU":
            thresh_val, binary_mask = cv2.threshold(pre_thresh, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            stats["threshold_used"] = float(thresh_val)
        elif config.mode == "ADAPTIVE_MEAN":
            binary_mask = cv2.adaptiveThreshold(pre_thresh, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 11, 2)
        elif config.mode == "ADAPTIVE_GAUSSIAN":
            binary_mask = cv2.adaptiveThreshold(pre_thresh, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
        else: # MANUAL
            _, binary_mask = cv2.threshold(pre_thresh, config.manual_value, 255, cv2.THRESH_BINARY)
            
        # Ensure we only keep pixels that are inside the veg_mask (background noise might have been introduced by adaptive)
        binary_mask = cv2.bitwise_and(binary_mask, binary_mask, mask=veg_mask)
        stats["stress_pixels"] = int(np.sum(binary_mask > 0))
        
        # 4. Morphology
        cleaned_mask = binary_mask.copy()
        if config.morph_open_k > 0 and config.morph_open_k % 2 == 1:
            k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (config.morph_open_k, config.morph_open_k))
            cleaned_mask = cv2.morphologyEx(cleaned_mask, cv2.MORPH_OPEN, k_open, iterations=config.morph_iterations)
        
        if config.morph_close_k > 0 and config.morph_close_k % 2 == 1:
            k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (config.morph_close_k, config.morph_close_k))
            cleaned_mask = cv2.morphologyEx(cleaned_mask, cv2.MORPH_CLOSE, k_close, iterations=config.morph_iterations)
            
        # 5. Connected Components and Filtering
        num_labels, label_map, cc_stats, _ = cv2.connectedComponentsWithStats(cleaned_mask, connectivity=8, ltype=cv2.CV_32S)
        
        frame_h, frame_w = cleaned_mask.shape
        margin = 5
        
        stats["initial_blobs"] = num_labels - 1
        
        # Filtering tracking
        blobs_after_area = 0
        blobs_after_solidity = 0
        blobs_after_aspect = 0
        final_blobs = 0
        
        accepted_areas = []
        final_contours = []
        final_bboxes = []
        
        for label in range(1, num_labels):
            pixel_count = int(cc_stats[label, cv2.CC_STAT_AREA])
            
            # Area filter
            if pixel_count < config.min_area or (config.max_area > 0 and pixel_count > config.max_area):
                continue
            blobs_after_area += 1
            
            x = int(cc_stats[label, cv2.CC_STAT_LEFT])
            y = int(cc_stats[label, cv2.CC_STAT_TOP])
            w = int(cc_stats[label, cv2.CC_STAT_WIDTH])
            h = int(cc_stats[label, cv2.CC_STAT_HEIGHT])
            
            # Border filter
            if config.remove_border:
                if x < margin or y < margin or (x + w) > (frame_w - margin) or (y + h) > (frame_h - margin):
                    continue
                    
            blob_mask = (label_map == label).astype(np.uint8) * 255
            contours, _ = cv2.findContours(blob_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not contours:
                continue
                
            contour = max(contours, key=cv2.contourArea)
            area = float(cv2.contourArea(contour))
            if area <= 0:
                continue
                
            # Circularity & Solidity filter
            perimeter = float(cv2.arcLength(contour, True))
            circularity = (4.0 * math.pi * area) / (perimeter * perimeter) if perimeter > 0 else 0.0
            hull = cv2.convexHull(contour)
            hull_area = float(cv2.contourArea(hull))
            solidity = area / hull_area if hull_area > 0 else 0.0
            
            if circularity < config.min_circularity:
                continue
            if solidity < config.min_solidity:
                continue
            blobs_after_solidity += 1
            
            # Aspect ratio filter
            rect = cv2.minAreaRect(contour)
            rect_w, rect_h = rect[1]
            aspect = float(rect_w / rect_h) if rect_h > 0 else 0.0
            if aspect < 1.0 and aspect > 0:
                aspect = 1.0 / aspect
            
            if aspect < config.min_aspect_ratio or aspect > config.max_aspect_ratio:
                continue
            blobs_after_aspect += 1
            
            # Final accept
            final_blobs += 1
            accepted_areas.append(area)
            final_contours.append(contour)
            final_bboxes.append((x, y, x + w, y + h))
            
        stats["after_area"] = blobs_after_area
        stats["after_solidity"] = blobs_after_solidity
        stats["after_aspect"] = blobs_after_aspect
        stats["final_blobs"] = final_blobs
        
        if accepted_areas:
            stats["avg_area"] = float(np.mean(accepted_areas))
            stats["max_area"] = float(np.max(accepted_areas))
            
        # 6. Generate Histogram Image
        plt.figure(figsize=(6, 4))
        valid_vari = normalised_vari[veg_mask > 0]
        plt.hist(valid_vari, bins=50, range=(0, 255), color='blue', alpha=0.7)
        if config.mode in ["OTSU", "MANUAL"]:
            plt.axvline(x=stats["threshold_used"], color='red', linestyle='dashed', linewidth=2)
        plt.title('VARI Distribution (0-255)')
        plt.xlabel('Normalized VARI')
        plt.ylabel('Pixel Count')
        plt.tight_layout()
        
        hist_canvas = plt.gcf().canvas
        hist_canvas.draw()
        # Matplotlib canvas tostring_rgb returns bytes, we can shape it
        width, height = hist_canvas.get_width_height()
        hist_img = np.frombuffer(hist_canvas.tostring_rgb(), dtype=np.uint8)
        hist_img = hist_img.reshape((height, width, 3))
        hist_bgr = cv2.cvtColor(hist_img, cv2.COLOR_RGB2BGR)
        plt.close()
        
        # 7. Generate Red Overlay Image
        overlay_img = bgr_image.copy()
        overlay = bgr_image.copy()
        cv2.drawContours(overlay, final_contours, -1, (0, 0, 255), -1) # Fill red
        alpha = 0.5
        cv2.addWeighted(overlay, alpha, overlay_img, 1 - alpha, 0, overlay_img)
        
        # Add bounding boxes on top of overlay
        for x, y, x2, y2 in final_bboxes:
            cv2.rectangle(overlay_img, (x, y), (x2, y2), (0, 0, 255), 2)
            
        # Compile visual intermediates
        intermediates = {
            "vari_map": normalised_vari,
            "binary_mask": binary_mask,
            "cleaned_mask": cleaned_mask,
            "histogram": hist_bgr,
            "overlay": overlay_img,
            "detections": overlay_img # same as overlay for simplicity
        }
        
        return stats, intermediates
