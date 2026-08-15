import os
import shutil
import time
from pathlib import Path
from config import settings, BASE_DIR
from services.storage_service import storage_service, MissionStorage
from services.sync_service import sync_worker

def cleanup():
    if getattr(settings, 'DATA_DIR', None) is None:
        settings.DATA_DIR = BASE_DIR / "data"
    if settings.DATA_DIR.exists():
        shutil.rmtree(settings.DATA_DIR)
    if settings.MISSIONS_DIR.exists():
        shutil.rmtree(settings.MISSIONS_DIR)
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings.MISSIONS_DIR.mkdir(parents=True, exist_ok=True)

def test_queue_and_prepare():
    print("\n--- TEST: Queue and Prepare ---")
    cleanup()
    storage = storage_service.create_mission_storage("test_mission")
    
    # Create a dummy image
    test_img = storage.root / "images" / "test.jpg"
    test_img.parent.mkdir(parents=True, exist_ok=True)
    test_img.write_text("fake image content")
    
    # Queue it
    storage.queue_file("images/test.jpg", "image")
    
    # Verify it is QUEUED
    manifest = storage.read_manifest()
    assert manifest["files"]["images/test.jpg"]["sync_status"] == "QUEUED"
    assert manifest["files"]["images/test.jpg"]["checksum"] is None
    print("PASS: File is QUEUED")
    
    # Start worker to process it
    sync_worker.start()
    time.sleep(1) # wait for poll
    sync_worker.stop()
    
    manifest = storage.read_manifest()
    assert manifest["files"]["images/test.jpg"]["sync_status"] == "READY_FOR_SYNC"
    assert manifest["files"]["images/test.jpg"]["checksum"] is not None
    print("PASS: File is READY_FOR_SYNC with checksum", manifest["files"]["images/test.jpg"]["checksum"])

def test_reconcile():
    print("\n--- TEST: Reconcile Manifest ---")
    cleanup()
    storage = storage_service.create_mission_storage("test_reconcile")
    
    # Create files
    img = storage.root / "images" / "orphan.jpg"
    img.parent.mkdir(parents=True, exist_ok=True)
    img.write_text("orphan")
    
    vid = storage.root / "video.mp4"
    vid.write_text("video")
    
    # Set status to COMPLETED so video gets queued
    storage.update_execution_state("COMPLETED", {})
    
    # Reconcile
    storage.reconcile_manifest()
    
    manifest = storage.read_manifest()
    assert "images/orphan.jpg" in manifest["files"]
    assert "video.mp4" in manifest["files"]
    assert manifest["files"]["images/orphan.jpg"]["sync_status"] == "QUEUED"
    print("PASS: Reconciled orphan files correctly")

if __name__ == "__main__":
    settings.DATA_DIR = BASE_DIR / "data"
    test_queue_and_prepare()
    test_reconcile()
