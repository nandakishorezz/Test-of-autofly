import os
import json
import zipfile
import uuid
import time
import dataclasses
from typing import List, Dict, Any

from vegetation.anomaly import Anomaly, AnomalyStatus
from vegetation.best_observation import BestObservation
from vegetation.projection_result import ProjectionResult
from vegetation.mission_candidate_builder import MissionCandidateBuilder

class OutputGenerator:
    """Packages the analysis results into Analysis_Result.zip."""
    
    @staticmethod
    def generate(extract_dir: str, inspection_targets_path: str, output_zip_path: str) -> None:
        with open(inspection_targets_path, 'r') as f:
            targets = json.load(f)
            
        anomalies = []
        for t in targets:
            a = Anomaly(
                anomaly_id=str(uuid.uuid4()),
                track_id=str(uuid.uuid4()),
                created_at=time.time(),
                updated_at=time.time(),
                status=AnomalyStatus.CONFIRMED,
                severity=t["severity"],
                confidence=t["confidence"] / 100.0,
                frames_visible=1,
                history_length=1,
                mean_vari=t["severity"],
                max_vari=t["severity"],
                average_vari=t["severity"],
                pixel_area=int(t["area_m2"] * 100), # placeholder mapping
                ground_area_estimate_m2=t["area_m2"],
                best_observation=BestObservation(
                    frame_uuid=str(uuid.uuid4()),
                    timestamp=time.time(),
                    latitude=t["latitude"],
                    longitude=t["longitude"],
                    altitude=0.0,
                    heading=0.0,
                    yaw=0.0,
                    ground_speed=0.0,
                    mission_progress=1.0,
                    waypoint_index=0,
                    centroid=(0.0, 0.0),
                    bounding_box=(0, 0, 0, 0),
                    distance_from_image_center=0.0,
                    mean_vari=t["severity"],
                    camera_resolution=(1920, 1080),
                    camera_fov=(62.2, 48.8),
                    camera_mount_angle=-90.0
                ),
                projection_result=ProjectionResult(
                    latitude=t["latitude"],
                    longitude=t["longitude"],
                    ground_offset_x_m=0.0,
                    ground_offset_y_m=0.0,
                    ground_distance_m=0.0,
                    bearing_deg=0.0,
                    estimated_error_m=0.0,
                    projection_timestamp=time.time()
                )
            )
            anomalies.append(a)
            
        # Use existing MissionCandidateBuilder (part of Operation Planner logic)
        revisit_plan = MissionCandidateBuilder.build(anomalies, 0.0, 0.0, "analysis_job")
        
        revisit_path = os.path.join(extract_dir, "revisit.plan")
        with open(revisit_path, 'w') as f:
            if hasattr(revisit_plan, "model_dump"):
                plan_dict = revisit_plan.model_dump()
            elif dataclasses.is_dataclass(revisit_plan):
                plan_dict = dataclasses.asdict(revisit_plan)
            else:
                plan_dict = revisit_plan.__dict__
            json.dump(plan_dict, f, indent=2)
            
        # Create verification folder if it doesn't exist
        os.makedirs(os.path.join(extract_dir, "verification"), exist_ok=True)
        
        # Package into ZIP
        files_to_zip = [
            "detections.json",
            "projected_targets.json",
            "inspection_targets.json",
            "revisit.plan",
            "cluster_report.json",
            "processing_log.json"
        ]
        
        with zipfile.ZipFile(output_zip_path, 'w') as zf:
            for fname in files_to_zip:
                fpath = os.path.join(extract_dir, fname)
                if os.path.exists(fpath):
                    zf.write(fpath, fname)
                    
            verification_dir = os.path.join(extract_dir, "verification")
            for root, _, files in os.walk(verification_dir):
                for file in files:
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, extract_dir)
                    zf.write(full_path, rel_path)
