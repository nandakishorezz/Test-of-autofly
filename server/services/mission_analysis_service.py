import os
import json
import uuid
import time
import zipfile
import numpy as np
import cv2
from pathlib import Path
from sklearn.cluster import DBSCAN

from models.mission_package import MissionPackage
from services.mission_loader import MissionLoader
from services.mission_validator import MissionValidator
from services.frame_adapter import FrameAdapter
from services.observation_projector import ObservationProjector
from vegetation.vegetation_pipeline import VegetationPipeline
from vegetation.best_observation import BestObservation
from vegetation.anomaly import Anomaly
from vegetation.mission_candidate_builder import MissionCandidateBuilder
from vegetation.projection_result import ProjectionResult

def generate_visual_verification(image, regions, intermediates, output_path):
    """Generates the 5-stage verification composite."""
    # 1. Original RGB
    orig = image.copy()
    
    # 2. Vegetation Mask (FastSCNN)
    veg_mask = intermediates["fastscnn_mask"]
    veg_mask_color = cv2.cvtColor(veg_mask, cv2.COLOR_GRAY2BGR)
    
    # 3. VARI Heatmap
    vari = intermediates["vari_map"]
    # Normalize VARI [-1, 1] to [0, 255] for visualization
    vari_norm = np.clip((vari + 1.0) / 2.0 * 255, 0, 255).astype(np.uint8)
    vari_color = cv2.applyColorMap(vari_norm, cv2.COLORMAP_JET)
    
    # 4. Threshold Mask
    thresh = intermediates["binary_mask"]
    thresh_color = cv2.cvtColor(thresh, cv2.COLOR_GRAY2BGR)
    
    # 5. Detected Regions + IDs
    detected = orig.copy()
    for i, r in enumerate(regions):
        x, y, w, h = r.bounding_box
        cv2.rectangle(detected, (x, y), (x + w, y + h), (0, 0, 255), 2)
        cv2.putText(detected, f"R{i+1}", (x, max(0, y - 10)), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
                    
    # Resize all to a common width (e.g. 640) to stack vertically
    target_w = 640
    aspect = orig.shape[0] / orig.shape[1]
    target_h = int(target_w * aspect)
    
    def rsz(img):
        return cv2.resize(img, (target_w, target_h))
        
    stacked = np.vstack([
        rsz(orig),
        rsz(veg_mask_color),
        rsz(vari_color),
        rsz(thresh_color),
        rsz(detected)
    ])
    
    cv2.imwrite(output_path, stacked)


class MissionAnalysisService:
    JOBS = {}
    
    @classmethod
    def create_job(cls, zip_path: str) -> str:
        job_id = str(uuid.uuid4())
        cls.JOBS[job_id] = {
            "stage": "PENDING",
            "percent": 0,
            "images_processed": 0,
            "total_images": 0,
            "elapsed": 0.0,
            "start_time": time.time(),
            "results": None,
            "error": None,
            "zip_path": zip_path,
            "output_zip": None
        }
        return job_id
        
    @classmethod
    def run_analysis(cls, job_id: str):
        job = cls.JOBS[job_id]
        job["stage"] = "LOADING"
        
        try:
            pkg = MissionLoader.load_from_zip(job["zip_path"])
            is_valid, msg = MissionValidator.validate(pkg)
            if not is_valid:
                raise ValueError(f"Validation failed: {msg}")
                
            job["total_images"] = len(pkg.images)
            gps_valid, gps_msg = ObservationProjector.is_telemetry_valid(pkg)
            
            pipeline = VegetationPipeline()
            ctx = pipeline.start_session()
            
            projected_features = [] # strictly [lat, lon]
            projected_refs = [] # original regions/obs
            processing_log = []
            detection_timeline = {}
            total_veg_pixels = 0
            total_pixels = 0
            
            output_dir = os.path.join(pkg.temp_dir, "output")
            verification_dir = os.path.join(output_dir, "verification")
            os.makedirs(verification_dir, exist_ok=True)
            
            job["stage"] = "SEGMENTATION"
            for i, img_path in enumerate(pkg.images):
                basename = os.path.basename(img_path)
                meta = pkg.metadata.get(basename)
                if not meta:
                    continue
                    
                sf = FrameAdapter.load_frame(img_path, meta, i)
                if not sf:
                    continue
                    
                start_proc = time.time()
                
                # We request intermediates for the first 10 frames with regions
                return_intermediates = len(os.listdir(verification_dir)) < 10
                
                pipe_out = pipeline.process_frame(sf, return_intermediates=return_intermediates)
                if return_intermediates:
                    regions, intermediates = pipe_out
                else:
                    regions = pipe_out
                    intermediates = None
                    
                proc_time_ms = int((time.time() - start_proc) * 1000)
                
                # Tracking vegetation occupancy
                if intermediates and "fastscnn_mask" in intermediates:
                    veg_px = np.count_nonzero(intermediates["fastscnn_mask"])
                    tot_px = intermediates["fastscnn_mask"].size
                else:
                    # Rough fallback if no intermediates
                    veg_px = 0
                    tot_px = sf.image.size // 3
                    
                total_veg_pixels += veg_px
                total_pixels += tot_px
                
                detection_timeline[basename] = len(regions)
                
                log_entry = {
                    "image": basename,
                    "segmentation": "success",
                    "vari": "success",
                    "regions": len(regions),
                    "processing_time_ms": proc_time_ms
                }
                processing_log.append(log_entry)
                
                if len(regions) > 0 and intermediates and len(os.listdir(verification_dir)) < 10:
                    generate_visual_verification(sf.image, regions, intermediates, os.path.join(verification_dir, f"verify_{basename}"))
                
                for r in regions:
                    obs = BestObservation(
                        frame_uuid=sf.frame_uuid,
                        timestamp=sf.timestamp,
                        latitude=sf.lat,
                        longitude=sf.lon,
                        altitude=sf.alt,
                        heading=sf.heading,
                        yaw=sf.yaw,
                        ground_speed=sf.ground_speed,
                        mission_progress=sf.mission_progress,
                        waypoint_index=sf.waypoint,
                        centroid=r.centroid_px,
                        bounding_box=r.bounding_box,
                        distance_from_image_center=r.distance_from_center,
                        mean_vari=r.mean_vari,
                        camera_resolution=ctx.camera_resolution,
                        camera_fov=ctx.camera_fov,
                        camera_mount_angle=ctx.camera_mount_angle
                    )
                    
                    # Store extra metrics on the obs for clustering stats later
                    obs.image_basename = basename
                    obs.pixel_area = r.pixel_area
                    
                    if gps_valid:
                        # GUARANTEE: The GPS projection uses metadata.json (sf.lat/lon comes from FrameAdapter->metadata)
                        proj = ObservationProjector.project(obs)
                        if proj:
                            projected_features.append([proj.latitude, proj.longitude])
                            projected_refs.append((proj, obs))
                    else:
                        projected_features.append([0.0, 0.0])
                        proj = ProjectionResult(
                            latitude=0.0, longitude=0.0,
                            ground_offset_x_m=0.0, ground_offset_y_m=0.0,
                            ground_distance_m=0.0, bearing_deg=0.0,
                            estimated_error_m=0.0, projection_timestamp=time.time()
                        )
                        projected_refs.append((proj, obs))
                        
                job["images_processed"] = i + 1
                job["percent"] = int((i + 1) / job["total_images"] * 50)
                job["elapsed"] = time.time() - job["start_time"]
                
            pipeline.end_session()
            
            job["stage"] = "CLUSTERING"
            anomalies = []
            cluster_reports = []
            
            if projected_features:
                X = np.array(projected_features)
                
                if gps_valid:
                    # DBSCAN STRICTLY on geographic position
                    clustering = DBSCAN(eps=1e-4, min_samples=1).fit(X)
                    labels = clustering.labels_
                    
                    unique_labels = set(labels)
                    for k in unique_labels:
                        if k == -1: continue # Noise
                        class_member_mask = (labels == k)
                        cluster_members = [projected_refs[idx] for idx in range(len(labels)) if class_member_mask[idx]]
                        
                        center_lat = np.mean([p.latitude for p, _ in cluster_members])
                        center_lon = np.mean([p.longitude for p, _ in cluster_members])
                        
                        # Post-cluster statistics
                        avg_sev = np.mean([obs.mean_vari for _, obs in cluster_members])
                        max_sev = np.max([obs.mean_vari for _, obs in cluster_members])
                        avg_area = np.mean([obs.pixel_area for _, obs in cluster_members])
                        det_count = len(cluster_members)
                        images_contributing = list(set([obs.image_basename for _, obs in cluster_members]))
                        
                        # Confidence Heuristic (35% count, 25% area, 25% center dist, 15% seg)
                        # Count score: 1=50%, 3+=100%
                        c_count = min(1.0, 0.5 + (det_count - 1) * 0.25)
                        # Area score: normal 100px=20%, 1000px+=100%
                        c_area = min(1.0, avg_area / 1000.0)
                        # Center dist score: 0 dist=100%, near edge=0% (assuming 1920x1080 -> diag ~2200, center dist max ~1100)
                        avg_dist = np.mean([obs.distance_from_image_center for _, obs in cluster_members])
                        c_dist = max(0.0, 1.0 - (avg_dist / 1100.0))
                        c_seg = 0.9 # Hardcoded seg confidence for now
                        
                        confidence = (0.35 * c_count) + (0.25 * c_area) + (0.25 * c_dist) + (0.15 * c_seg)
                        
                        a = Anomaly(
                            anomaly_id=str(uuid.uuid4()),
                            severity=float(avg_sev),
                            confidence=float(confidence),
                            pixel_area_px=int(avg_area),
                            bounding_box=(0,0,0,0),
                            image_path=images_contributing[0] if images_contributing else "",
                            projection_result=ProjectionResult(
                                latitude=center_lat,
                                longitude=center_lon,
                                ground_offset_x_m=0.0, ground_offset_y_m=0.0,
                                ground_distance_m=0.0, bearing_deg=0.0,
                                estimated_error_m=0.0, projection_timestamp=time.time()
                            ),
                            detection_timestamp=time.time()
                        )
                        # Store extra stats
                        a.cluster_size = det_count
                        a.max_severity = float(max_sev)
                        anomalies.append(a)
                        
                        cluster_reports.append({
                            "cluster_id": k,
                            "latitude": center_lat,
                            "longitude": center_lon,
                            "images": images_contributing,
                            "severity": float(avg_sev),
                            "confidence": float(confidence * 100),
                            "area_px": int(avg_area),
                            "detections": det_count
                        })
            
            job["percent"] = 75
            job["stage"] = "MISSION_GENERATION"
            start_lat = pkg.metadata[list(pkg.metadata.keys())[0]].latitude if pkg.metadata else 0.0
            start_lon = pkg.metadata[list(pkg.metadata.keys())[0]].longitude if pkg.metadata else 0.0
            
            mission_candidate = MissionCandidateBuilder.build(anomalies, start_lat, start_lon, "analysis_job")
            
            job["stage"] = "PACKAGING"
            
            avg_processing_time = np.mean([log["processing_time_ms"] for log in processing_log]) if processing_log else 0
            veg_occupancy = (total_veg_pixels / total_pixels * 100) if total_pixels > 0 else 0
            
            summary = {
                "total_images": job["total_images"],
                "images_processed": len(processing_log),
                "stress_regions_found": len(projected_features),
                "clustered_targets": len(anomalies),
                "gps_valid": gps_valid,
                "gps_message": gps_msg,
                "average_processing_time_ms": avg_processing_time,
                "total_processing_time_s": job["elapsed"],
                "vegetation_occupancy_percent": veg_occupancy,
                "detection_timeline": [{"image": k, "regions": v} for k, v in detection_timeline.items()]
            }
            with open(os.path.join(output_dir, "summary.json"), "w") as f:
                json.dump(summary, f, indent=2)
                
            with open(os.path.join(output_dir, "processing_log.json"), "w") as f:
                json.dump(processing_log, f, indent=2)
                
            with open(os.path.join(output_dir, "cluster_report.json"), "w") as f:
                json.dump(cluster_reports, f, indent=2)
                
            with open(os.path.join(output_dir, "revisit.plan"), "w") as f:
                json.dump(mission_candidate.model_dump() if hasattr(mission_candidate, "model_dump") else mission_candidate.__dict__, f, indent=2)
                
            geojson = {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {
                            "type": "Point",
                            "coordinates": [a.projection_result.longitude, a.projection_result.latitude]
                        },
                        "properties": {
                            "severity": a.severity,
                            "cluster_size": getattr(a, 'cluster_size', 1),
                            "confidence": a.confidence * 100
                        }
                    }
                    for a in anomalies
                ]
            }
            with open(os.path.join(output_dir, "clusters.geojson"), "w") as f:
                json.dump(geojson, f, indent=2)
                
            output_zip = os.path.join(pkg.temp_dir, "Analysis_Result.zip")
            with zipfile.ZipFile(output_zip, 'w') as zf:
                for root, dirs, files in os.walk(output_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        zf.write(file_path, os.path.relpath(file_path, output_dir))
                        
            job["output_zip"] = output_zip
            job["results"] = summary
            job["stage"] = "COMPLETED"
            job["percent"] = 100
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            job["stage"] = "FAILED"
            job["error"] = str(e)
            
        finally:
            job["elapsed"] = time.time() - job["start_time"]
