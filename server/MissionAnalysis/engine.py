import os
import cv2
import json
import tempfile
import shutil
from typing import Optional

from .zip_loader import ZipLoader
from .segmentation import SegmentationStage
from .stress_detector import StressDetector
from .gps_projector import GPSProjector
from .clustering import ClusteringStage
from .output_generator import OutputGenerator

class MissionAnalysisEngine:
    """Offline engine for Drone Mission Analysis."""
    
    @classmethod
    def analyze(cls, zip_path: str) -> str:
        """
        Public entry point as requested.
        Creates a temp directory, runs the pipeline, and returns the path to Analysis_Result.zip.
        """
        temp_dir = tempfile.mkdtemp(prefix="mission_analysis_")
        output_zip = os.path.join(temp_dir, "Analysis_Result.zip")
        cls.run(zip_path, temp_dir)
        return output_zip
        
    @classmethod
    def run(cls, input_zip: str, output_directory: str) -> None:
        """
        Executes the full offline pipeline cleanly.
        """
        os.makedirs(output_directory, exist_ok=True)
        
        # 1. Zip Loader
        image_paths, metadata = ZipLoader.load(input_zip, output_directory)
        
        # Determine image dimensions from first image if available
        img_w, img_h = 1920, 1080
        if image_paths:
            img = cv2.imread(image_paths[0])
            if img is not None:
                img_h, img_w = img.shape[:2]
        
        # 2 & 3. Segmentation and Stress Detection
        seg_stage = SegmentationStage()
        stress_stage = StressDetector()
        
        all_detections = []
        verification_dir = os.path.join(output_directory, "verification")
        os.makedirs(verification_dir, exist_ok=True)
        
        for img_path in image_paths:
            bgr_image = cv2.imread(img_path)
            if bgr_image is None:
                continue
                
            basename = os.path.basename(img_path)
            
            # Step 2: Segmentation
            veg_mask = seg_stage.segment(bgr_image)
            
            # Step 3: Stress Detection
            detections, intermediates = stress_stage.detect(bgr_image, veg_mask, basename)
            all_detections.extend(detections)
            
            # Generate verification images for ALL frames so the UI can display them
            cls._generate_verification(bgr_image, veg_mask, intermediates, detections, os.path.join(verification_dir, f"verify_{basename}"))
        detections_path = os.path.join(output_directory, "detections.json")
        with open(detections_path, 'w') as f:
            json.dump(all_detections, f, indent=2)
            
        # 4. GPS Projector
        metadata_path = os.path.join(output_directory, "metadata.json")
        projected_path = os.path.join(output_directory, "projected_targets.json")
        if os.path.exists(metadata_path):
            GPSProjector.project(detections_path, metadata_path, projected_path, img_w, img_h)
        else:
            # Fallback if no metadata
            with open(projected_path, 'w') as f:
                json.dump([], f)
                
        # 5. Clustering
        inspection_path = os.path.join(output_directory, "inspection_targets.json")
        cluster_report_path = os.path.join(output_directory, "cluster_report.json")
        ClusteringStage.cluster(projected_path, inspection_path, cluster_report_path, eps_meters=1.5)
        
        # Write dummy processing_log.json
        processing_log_path = os.path.join(output_directory, "processing_log.json")
        with open(processing_log_path, 'w') as f:
            json.dump({"status": "completed", "images_processed": len(image_paths)}, f, indent=2)
        
        # 6. Output Generator
        output_zip_path = os.path.join(output_directory, "Analysis_Result.zip")
        OutputGenerator.generate(output_directory, inspection_path, output_zip_path)
        
    @staticmethod
    def _generate_verification(orig, veg_mask, intermediates, detections, out_path):
        import numpy as np
        
        # Create subfolder for this image
        base = os.path.basename(out_path).replace('verify_', '').replace('.jpg', '')
        out_dir = os.path.dirname(out_path)
        img_dir = os.path.join(out_dir, base)
        os.makedirs(img_dir, exist_ok=True)
        # Scale 0/1 mask to 0/255 for visualization
        veg_mask_255 = (veg_mask * 255).astype(np.uint8)
        veg_color = cv2.cvtColor(veg_mask_255, cv2.COLOR_GRAY2BGR)
        
        vari = intermediates["vari_map"]
        vari_norm = np.clip((vari + 1.0) / 2.0 * 255, 0, 255).astype(np.uint8)
        vari_color = cv2.applyColorMap(vari_norm, cv2.COLORMAP_JET)
        
        thresh = intermediates["binary_mask"]
        thresh_color = cv2.cvtColor(thresh, cv2.COLOR_GRAY2BGR)
        
        det_img = orig.copy()
        for d in detections:
            x1, y1, x2, y2 = d["bbox"]
            cv2.rectangle(det_img, (x1, y1), (x2, y2), (0, 0, 255), 2)
            cv2.putText(det_img, f"ID:{d['id']}", (x1, max(0, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
            
        cv2.imwrite(os.path.join(img_dir, "original.jpg"), orig)
        cv2.imwrite(os.path.join(img_dir, "vegetation.jpg"), veg_color)
        cv2.imwrite(os.path.join(img_dir, "vari.jpg"), vari_color)
        cv2.imwrite(os.path.join(img_dir, "threshold.jpg"), thresh_color)
        cv2.imwrite(os.path.join(img_dir, "detections.jpg"), det_img)
