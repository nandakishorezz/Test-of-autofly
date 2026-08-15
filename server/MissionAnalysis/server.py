import os
import time
import shutil
import asyncio
from fastapi import FastAPI, UploadFile, File, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Need to dynamically append parent to path so we can import engine
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from MissionAnalysis.engine import MissionAnalysisEngine
from MissionAnalysis.tunable_stress_detector import TunableStressDetector, ThresholdConfig

app = FastAPI(title="Mission Analysis Workspace", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
RESULTS_DIR = os.path.join(BASE_DIR, "Results")

os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

class ProcessingStatus:
    status = "idle"  # idle, processing, complete, error
    message = ""
    progress = 0
    
def run_analysis_task(zip_path: str, out_dir: str):
    try:
        ProcessingStatus.status = "processing"
        ProcessingStatus.progress = 10
        ProcessingStatus.message = "Extracting and Parsing Metadata..."
        time.sleep(1) # Fake delay for UI demo
        
        # Engine runs everything sequentially and synchronously right now
        MissionAnalysisEngine.run(zip_path, out_dir)
        
        ProcessingStatus.status = "complete"
        ProcessingStatus.progress = 100
        ProcessingStatus.message = "Analysis Complete!"
    except Exception as e:
        ProcessingStatus.status = "error"
        ProcessingStatus.message = str(e)
        import traceback
        traceback.print_exc()

@app.post("/api/upload")
async def upload_mission(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    # Clean previous state
    if os.path.exists(RESULTS_DIR):
        shutil.rmtree(RESULTS_DIR)
    os.makedirs(RESULTS_DIR, exist_ok=True)
    
    zip_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(zip_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    ProcessingStatus.status = "processing"
    ProcessingStatus.progress = 0
    ProcessingStatus.message = "Starting Engine..."
    
    background_tasks.add_task(run_analysis_task, zip_path, RESULTS_DIR)
    
    return {"message": "Upload successful, processing started."}

@app.get("/api/status")
def get_status():
    return {
        "status": ProcessingStatus.status,
        "progress": ProcessingStatus.progress,
        "message": ProcessingStatus.message
    }

class TuneRequest(BaseModel):
    image_name: str
    mode: str = "OTSU"
    manual_value: int = 127
    gaussian_blur_k: int = 0
    median_blur_k: int = 0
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

@app.post("/api/tune")
def tune_image(req: TuneRequest):
    import cv2
    import numpy as np
    
    img_dir = os.path.join(RESULTS_DIR, "verification", req.image_name)
    orig_path = os.path.join(img_dir, "original.jpg")
    veg_path = os.path.join(img_dir, "vegetation.jpg")
    
    if not os.path.exists(orig_path) or not os.path.exists(veg_path):
        return JSONResponse(status_code=404, content={"message": "Image not found"})
        
    bgr_image = cv2.imread(orig_path)
    veg_color = cv2.imread(veg_path, cv2.IMREAD_GRAYSCALE)
    veg_mask = (veg_color > 127).astype(np.uint8)
    
    config = ThresholdConfig(
        mode=req.mode,
        manual_value=req.manual_value,
        gaussian_blur_k=req.gaussian_blur_k,
        median_blur_k=req.median_blur_k,
        min_area=req.min_area,
        max_area=req.max_area,
        morph_open_k=req.morph_open_k,
        morph_close_k=req.morph_close_k,
        morph_iterations=req.morph_iterations,
        min_circularity=req.min_circularity,
        min_solidity=req.min_solidity,
        min_aspect_ratio=req.min_aspect_ratio,
        max_aspect_ratio=req.max_aspect_ratio,
        remove_border=req.remove_border
    )
    
    stats, intermediates = TunableStressDetector.detect(bgr_image, veg_mask, config)
    
    # Save intermediates for UI to load
    tune_dir = os.path.join(RESULTS_DIR, "tuning_live")
    os.makedirs(tune_dir, exist_ok=True)
    
    # vari_map and binary_mask are grayscale, we need to convert to color to save properly if needed
    vari_color = cv2.applyColorMap(intermediates["vari_map"], cv2.COLORMAP_JET)
    binary_color = cv2.cvtColor(intermediates["binary_mask"], cv2.COLOR_GRAY2BGR)
    cleaned_color = cv2.cvtColor(intermediates["cleaned_mask"], cv2.COLOR_GRAY2BGR)
    
    cv2.imwrite(os.path.join(tune_dir, "vari.jpg"), vari_color)
    cv2.imwrite(os.path.join(tune_dir, "threshold.jpg"), binary_color)
    cv2.imwrite(os.path.join(tune_dir, "morphology.jpg"), cleaned_color)
    cv2.imwrite(os.path.join(tune_dir, "histogram.jpg"), intermediates["histogram"])
    cv2.imwrite(os.path.join(tune_dir, "overlay.jpg"), intermediates["overlay"])
    
    # We add a random cache-buster to stats so the UI can force reload images
    import random
    stats["cb"] = random.randint(10000, 99999)
    
    return stats


# Mount static folders for serving the UI and the generated Results
app.mount("/results", StaticFiles(directory=RESULTS_DIR), name="results")
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    print("Starting Mission Analysis Workspace Server on port 8001...")
    uvicorn.run(app, host="0.0.0.0", port=8001)
