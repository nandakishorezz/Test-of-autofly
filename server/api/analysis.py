from fastapi import Depends, APIRouter, File, UploadFile, BackgroundTasks
from api.dependencies.auth import require_role
from services.auth_service import Role
from fastapi.responses import JSONResponse, FileResponse
import tempfile
import os
import shutil
from services.mission_analysis_service import MissionAnalysisService

router = APIRouter(prefix="/api/analysis", tags=["Mission Analysis"])

@router.post("/upload", dependencies=[Depends(require_role(Role.MISSION_OPERATOR))])
async def upload_mission_package(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """Upload a Mission Package ZIP and start analysis."""
    if not file.filename.endswith('.zip'):
        return JSONResponse(status_code=400, content={"message": "File must be a ZIP archive."})
        
    temp_zip_path = os.path.join(tempfile.gettempdir(), file.filename)
    with open(temp_zip_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    job_id = MissionAnalysisService.create_job(temp_zip_path)
    background_tasks.add_task(MissionAnalysisService.run_analysis, job_id)
    
    return {"job_id": job_id}

@router.get("/status/{job_id}", dependencies=[Depends(require_role(Role.READ_ONLY))])
async def get_status(job_id: str):
    """Get the current progress of the analysis job."""
    if job_id not in MissionAnalysisService.JOBS:
        return JSONResponse(status_code=404, content={"message": "Job not found"})
        
    job = MissionAnalysisService.JOBS[job_id]
    return {
        "stage": job["stage"],
        "percent": job["percent"],
        "images_processed": job["images_processed"],
        "total_images": job["total_images"],
        "elapsed": job["elapsed"]
    }

@router.get("/result/{job_id}", dependencies=[Depends(require_role(Role.READ_ONLY))])
async def get_result(job_id: str):
    """Get the final JSON result summary."""
    if job_id not in MissionAnalysisService.JOBS:
        return JSONResponse(status_code=404, content={"message": "Job not found"})
        
    job = MissionAnalysisService.JOBS[job_id]
    if job["stage"] == "FAILED":
        return JSONResponse(status_code=500, content={"message": job["error"]})
        
    return job["results"] or {}

@router.get("/download/{job_id}", dependencies=[Depends(require_role(Role.READ_ONLY))])
async def download_result(job_id: str):
    """Download the final Analysis_Result.zip."""
    if job_id not in MissionAnalysisService.JOBS:
        return JSONResponse(status_code=404, content={"message": "Job not found"})
        
    job = MissionAnalysisService.JOBS[job_id]
    if not job["output_zip"] or not os.path.exists(job["output_zip"]):
        return JSONResponse(status_code=404, content={"message": "Result ZIP not ready or missing."})
        
    return FileResponse(
        path=job["output_zip"],
        filename="Analysis_Result.zip",
        media_type="application/zip"
    )
