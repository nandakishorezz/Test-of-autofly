import logging
import os
import time
import json
import uuid
import uuid as uuid_lib
from pathlib import Path
from fastapi import APIRouter, File, UploadFile, HTTPException, Depends
from api.dependencies.auth import require_role
from services.auth_service import Role
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
import cv2
import numpy as np

from vegetation.segmentation import SegmentationEngine
from vegetation.vari_processor import VARIProcessor
from vegetation.threshold_processor import ThresholdProcessor
from vegetation.morphology_processor import MorphologyProcessor
from vegetation.region_extractor import RegionExtractor
from vegetation.synchronized_frame import SynchronizedFrame
from vegetation.tracking_manager import TrackingManager
from vegetation.mission_session_context import MissionSessionContext
from vegetation.gps_validator import GPSValidator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/debug", tags=["debug"])

DEBUG_CACHE_DIR = Path("uploads/debug_cache")

# Initialize stateless processors once for the router
segmentation_engine = SegmentationEngine()
vari_processor = VARIProcessor()
threshold_processor = ThresholdProcessor()
morphology_processor = MorphologyProcessor()
region_extractor = RegionExtractor()

class DebugConfig(BaseModel):
    MORPH_OPEN_KERNEL_SIZE: int = 5
    MORPH_CLOSE_KERNEL_SIZE: int = 5
    MORPH_OPEN_ITERATIONS: int = 1
    MORPH_CLOSE_ITERATIONS: int = 1
    REGION_MIN_PIXEL_COUNT: int = 50
    REGION_MAX_PIXEL_COUNT: int = 0
    REGION_BORDER_MARGIN_PX: int = 10
    REGION_MAX_AREA_FRACTION: float = 0.5
    REGION_MIN_CIRCULARITY: float = 0.05
    VARI_THRESHOLD: float = 0.0
    VARI_OTSU_SCALE: float = 1.0


@router.post("/upload", dependencies=[Depends(require_role(Role.ADMIN))])
async def upload_debug_session(video: UploadFile = File(...), telemetry: UploadFile = File(None)):
    """Uploads a video and telemetry JSON to create a new debug session."""
    session_id = str(uuid.uuid4())
    session_dir = DEBUG_CACHE_DIR / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    
    video_path = session_dir / "video.mp4"
    with open(video_path, "wb") as buffer:
        buffer.write(await video.read())
        
    if telemetry:
        telemetry_path = session_dir / "telemetry.json"
        with open(telemetry_path, "wb") as buffer:
            buffer.write(await telemetry.read())
            
    # Get total frames
    cap = cv2.VideoCapture(str(video_path))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    
    return {"session_id": session_id, "total_frames": total_frames, "fps": fps}


@router.post("/run-gps-validation/{session_id}", dependencies=[Depends(require_role(Role.ADMIN))])
async def run_gps_validation(session_id: str, config: DebugConfig):
    session_dir = DEBUG_CACHE_DIR / session_id
    video_path = session_dir / "video.mp4"
    telemetry_path = session_dir / "telemetry.json"
    
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Session not found")
        
    telemetry_data = []
    if telemetry_path.exists():
        with open(telemetry_path) as f:
            telemetry_data = json.load(f)
            
    cap = cv2.VideoCapture(str(video_path))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    
    tracker = TrackingManager()
    session_ctx = MissionSessionContext.from_settings()
    
    # Process all frames
    for frame_num in range(total_frames):
        ret, frame = cap.read()
        if not ret:
            break
            
        # Get telemetry for this frame (mock or read from JSON)
        t_obj = telemetry_data[frame_num] if frame_num < len(telemetry_data) else {}
        
        sf = SynchronizedFrame(
            frame_uuid=str(uuid_lib.uuid4()),
            frame_number=frame_num,
            timestamp=time.time() + (frame_num / fps),
            image=frame,
            lat=t_obj.get("latitude", 0.0),
            lon=t_obj.get("longitude", 0.0),
            alt=t_obj.get("altitude", 30.0),
            heading=t_obj.get("heading", 0.0),
            yaw=t_obj.get("yaw", 0.0)
        )
        
        # Override config mount angle if pitch is provided
        pitch = t_obj.get("pitch", -90.0)
        session_ctx.camera_mount_angle = pitch
        
        # Run subset of pipeline
        fastscnn_mask, _ = segmentation_engine.predict(frame)
        veg_mask_255 = fastscnn_mask * 255
        masked_image = cv2.bitwise_and(frame, frame, mask=fastscnn_mask)
        vari_map = vari_processor.process(masked_image)
        binary_mask = threshold_processor.process(vari_map, config.dict())
        cleaned_mask = morphology_processor.process(binary_mask, config.dict())
        
        regions = region_extractor.extract(sf, cleaned_mask, vari_map, config.dict())
        tracker.update(regions, sf, session_ctx)
        
    cap.release()
    
    # Flush remaining tracks to finished
    for track in tracker._tracks:
        track.state = track.state.FINISHED
        track.best_observation_frozen = True
        session_ctx.add_completed_track(track)
        
    # Validate tracks
    inspection_targets = []
    gps_validation_records = []
    
    for ct in session_ctx.completed_tracks:
        if ct.best_observation:
            target, record = GPSValidator.validate(ct)
            inspection_targets.append(target.to_dict())
            gps_validation_records.append(record.to_dict())
            
    # Export JSONs
    with open(session_dir / "inspection_targets.json", "w") as f:
        json.dump(inspection_targets, f, indent=2)
        
    with open(session_dir / "gps_validation.json", "w") as f:
        json.dump(gps_validation_records, f, indent=2)
        
    return {
        "status": "success",
        "targets_found": len(inspection_targets)
    }


@router.post("/process-frame/{session_id}/{frame_num}", dependencies=[Depends(require_role(Role.ADMIN))])
async def process_frame(session_id: str, frame_num: int, config: DebugConfig):
    session_dir = DEBUG_CACHE_DIR / session_id
    video_path = session_dir / "video.mp4"
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Session not found")
        
    frame_dir = session_dir / f"frame_{frame_num:04d}"
    frame_dir.mkdir(parents=True, exist_ok=True)
    
    # Extract frame
    cap = cv2.VideoCapture(str(video_path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
    ret, frame = cap.read()
    cap.release()
    
    if not ret:
        raise HTTPException(status_code=400, detail="Frame out of bounds")
        
    cv2.imwrite(str(frame_dir / "original.jpg"), frame)
    
    conf_dict = config.dict()
    stats = {}
    times = {}
    
    t0 = time.perf_counter()
    
    # 1. FastSCNN Segmentation
    t1 = time.perf_counter()
    fastscnn_mask, prob_map = segmentation_engine.predict(frame)
    times["segmentation_ms"] = (time.perf_counter() - t1) * 1000
    
    # Colored output for Segmentation (0=Black, 1=Green, 2=Orange)
    seg_color = np.zeros_like(frame)
    seg_color[fastscnn_mask == 1] = [0, 255, 0] # Green for class 1
    # If there are more classes, add them here. For now, binary veg mask.
    cv2.imwrite(str(frame_dir / "segmentation.png"), seg_color)
    cv2.imwrite(str(frame_dir / "probability.png"), prob_map)
    
    # Vegetation Mask (Binary)
    veg_mask_255 = fastscnn_mask * 255
    cv2.imwrite(str(frame_dir / "mask.png"), veg_mask_255)
    
    # 2. Masked RGB
    masked_image = cv2.bitwise_and(frame, frame, mask=fastscnn_mask)
    cv2.imwrite(str(frame_dir / "masked_rgb.jpg"), masked_image)
    
    # 3. VARI
    t2 = time.perf_counter()
    vari_map = vari_processor.process(masked_image)
    times["vari_ms"] = (time.perf_counter() - t2) * 1000
    
    # Save VARI as heatmap
    vari_norm = ((np.clip(vari_map, -1, 1) + 1.0) / 2.0 * 255).astype(np.uint8)
    vari_color = cv2.applyColorMap(vari_norm, cv2.COLORMAP_JET)
    cv2.imwrite(str(frame_dir / "vari.jpg"), vari_color)
    
    # 4. Threshold
    t3 = time.perf_counter()
    binary_mask = threshold_processor.process(vari_map, conf_dict)
    times["threshold_ms"] = (time.perf_counter() - t3) * 1000
    cv2.imwrite(str(frame_dir / "threshold.png"), binary_mask)
    
    # 5. Morphology
    t4 = time.perf_counter()
    cleaned_mask = morphology_processor.process(binary_mask, conf_dict)
    times["morphology_ms"] = (time.perf_counter() - t4) * 1000
    
    # 6. Region Extraction
    t5 = time.perf_counter()
    sf = SynchronizedFrame(
        frame_uuid=str(uuid_lib.uuid4()),
        timestamp=time.time(),
        image=frame,
        drone_state=None
    )
    regions = region_extractor.extract(sf, cleaned_mask, vari_map, conf_dict)
    times["extraction_ms"] = (time.perf_counter() - t5) * 1000
    
    # Draw Regions
    regions_img = frame.copy()
    region_data = []
    
    for r in regions:
        x, y, w, h = r.bounding_box
        cv2.rectangle(regions_img, (x, y), (x+w, y+h), (0, 0, 255), 2)
        cv2.putText(regions_img, r.temporary_region_id[:4], (x, y-5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
        region_data.append({
            "id": r.temporary_region_id,
            "centroid": r.centroid,
            "area": r.area,
            "bounding_box": r.bounding_box,
            "pixel_count": r.pixel_count,
            "mean_vari": r.mean_vari
        })
    cv2.imwrite(str(frame_dir / "regions.jpg"), regions_img)
    
    times["total_ms"] = (time.perf_counter() - t0) * 1000
    
    # Calculate stats
    total_pixels = frame.shape[0] * frame.shape[1]
    veg_pixels = np.count_nonzero(fastscnn_mask)
    
    stats = {
        "vegetation_pct": round(veg_pixels / total_pixels * 100, 2),
        "background_pct": round((total_pixels - veg_pixels) / total_pixels * 100, 2),
        "mean_vari": round(float(np.mean(vari_map[fastscnn_mask == 1])) if veg_pixels > 0 else 0, 4),
        "max_vari": round(float(np.max(vari_map)) if veg_pixels > 0 else 0, 4),
        "accepted_regions": len(regions),
        "largest_region_area": max([r.area for r in regions]) if regions else 0,
        "avg_region_area": round(np.mean([r.area for r in regions]), 2) if regions else 0,
        "times": times,
        "regions": region_data
    }
    
    with open(frame_dir / "stats.json", "w") as f:
        json.dump(stats, f)
        
    # Save raw data for Pixel Inspector
    np.savez_compressed(
        frame_dir / "raw_data.npz",
        vari_map=vari_map,
        prob_map=prob_map,
        fastscnn_mask=fastscnn_mask,
        threshold_mask=binary_mask,
        morphology_mask=cleaned_mask,
        frame=frame
    )
    
    return stats


@router.get("/image/{session_id}/{frame_num}/{stage}", dependencies=[Depends(require_role(Role.ADMIN))])
async def get_image(session_id: str, frame_num: int, stage: str):
    session_dir = DEBUG_CACHE_DIR / session_id
    frame_dir = session_dir / f"frame_{frame_num:04d}"
    
    valid_stages = {
        "original": "original.jpg",
        "segmentation": "segmentation.png",
        "probability": "probability.png",
        "mask": "mask.png",
        "masked_rgb": "masked_rgb.jpg",
        "vari": "vari.jpg",
        "threshold": "threshold.png",
        "regions": "regions.jpg"
    }
    
    if stage not in valid_stages:
        raise HTTPException(status_code=400, detail="Invalid stage")
        
    file_path = frame_dir / valid_stages[stage]
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Image not found")
        
    return FileResponse(file_path)


@router.get("/pixel/{session_id}/{frame_num}", dependencies=[Depends(require_role(Role.ADMIN))])
async def pixel_inspector(session_id: str, frame_num: int, x: int, y: int):
    session_dir = DEBUG_CACHE_DIR / session_id
    frame_dir = session_dir / f"frame_{frame_num:04d}"
    raw_path = frame_dir / "raw_data.npz"
    stats_path = frame_dir / "stats.json"
    
    if not raw_path.exists() or not stats_path.exists():
        raise HTTPException(status_code=404, detail="Frame data not found")
        
    with np.load(raw_path) as data:
        vari_map = data["vari_map"]
        prob_map = data["prob_map"]
        fastscnn_mask = data["fastscnn_mask"]
        threshold_mask = data["threshold_mask"]
        morph_mask = data["morphology_mask"]
        frame = data["frame"]
        
    if y >= frame.shape[0] or x >= frame.shape[1]:
        raise HTTPException(status_code=400, detail="Coordinate out of bounds")
        
    b, g, r = frame[y, x]
    vari_val = vari_map[y, x]
    prob_val = prob_map[y, x]
    class_val = fastscnn_mask[y, x]
    thresh_val = threshold_mask[y, x]
    morph_val = morph_mask[y, x]
    
    # Load region ID if inside one
    with open(stats_path) as f:
        stats = json.load(f)
        
    region_id = None
    for region in stats.get("regions", []):
        rx, ry, rw, rh = region["bounding_box"]
        if rx <= x <= rx + rw and ry <= y <= ry + rh:
            # We are inside the bounding box. (For more accuracy, we could check the contour)
            region_id = region["id"]
            break
            
    return {
        "rgb": {"r": int(r), "g": int(g), "b": int(b)},
        "segmentation": {
            "class": int(class_val),
            "confidence_pct": round((prob_val / 255.0) * 100, 2)
        },
        "vari": round(float(vari_val), 4),
        "threshold": "Accepted" if thresh_val > 0 else "Rejected",
        "morphology": "Preserved" if morph_val > 0 else "Removed",
        "region_id": region_id
    }
