import json
import threading
from pathlib import Path

import pytest
import cv2
import numpy as np

from config import settings
from services.storage_service import MissionStorage, storage_service

@pytest.fixture
def mission_dir(tmp_path):
    settings.MISSIONS_DIR = tmp_path
    return tmp_path

@pytest.fixture
def mission_storage(mission_dir):
    return storage_service.create_mission_storage("test_mission")

def test_1_and_4_and_5_concurrent_manifest_writers(mission_storage):
    """TEST 1, 4, 5: Two concurrent manifest writers cannot lose each other's updates."""
    barrier = threading.Barrier(2)

    def writer_a():
        barrier.wait()
        mission_storage.queue_file("file_a.txt", "text")

    def writer_b():
        barrier.wait()
        mission_storage.queue_file("file_b.txt", "text")

    (mission_storage.root / "file_a.txt").write_text("A")
    (mission_storage.root / "file_b.txt").write_text("B")

    t1 = threading.Thread(target=writer_a)
    t2 = threading.Thread(target=writer_b)

    t1.start()
    t2.start()

    t1.join()
    t2.join()

    manifest = mission_storage.read_manifest()
    # TEST 4: Valid JSON (read_manifest would fail otherwise)
    # TEST 1 & 5: Both updates survive
    assert "file_a.txt" in manifest["files"]
    assert "file_b.txt" in manifest["files"]
    assert manifest["files"]["file_a.txt"]["sync_status"] == "QUEUED"
    assert manifest["files"]["file_b.txt"]["sync_status"] == "QUEUED"

def test_2_mission_runner_and_sync_worker_concurrent(mission_storage):
    """TEST 2: MissionRunner queues while SyncWorker processes."""
    (mission_storage.root / "photo_1.jpg").write_text("dummy")
    (mission_storage.root / "photo_2.jpg").write_text("dummy")
    mission_storage.queue_file("photo_1.jpg", "image")

    barrier1 = threading.Barrier(2)
    barrier2 = threading.Barrier(2)

    class InterceptedStorage(MissionStorage):
        def update_manifest_sync_status(self, *args, **kwargs):
            barrier1.wait()  # wait for photo_2 to be queued
            barrier2.wait()  # hold before update
            return super().update_manifest_sync_status(*args, **kwargs)

    sync_storage = InterceptedStorage(mission_storage.root, mission_storage.mission_id, mission_storage.mission_name)

    def sync_worker_thread():
        preparing = sync_storage.transition_queued_to_preparing()
        if preparing:
            entry = preparing[0]
            sync_storage.update_manifest_sync_status(entry["relative_path"], "READY_FOR_SYNC")

    def mission_runner_thread():
        barrier1.wait()
        mission_storage.queue_file("photo_2.jpg", "image")
        barrier2.wait()

    t_sync = threading.Thread(target=sync_worker_thread)
    t_run = threading.Thread(target=mission_runner_thread)

    t_sync.start()
    t_run.start()

    t_sync.join()
    t_run.join()

    manifest = mission_storage.read_manifest()
    assert "photo_1.jpg" in manifest["files"]
    assert "photo_2.jpg" in manifest["files"]
    assert manifest["files"]["photo_1.jpg"]["sync_status"] == "READY_FOR_SYNC"
    assert manifest["files"]["photo_2.jpg"]["sync_status"] == "QUEUED"

def test_3_idempotency(mission_storage):
    """TEST 3: Repeated queueing is idempotent."""
    (mission_storage.root / "photo_1.jpg").write_text("dummy")
    mission_storage.queue_file("photo_1.jpg", "image")
    mission_storage.queue_file("photo_1.jpg", "image")
    manifest = mission_storage.read_manifest()
    assert len(manifest["files"]) == 1

def test_6_to_10_image_reconciliation(mission_storage):
    """TEST 6, 7, 8, 9, 10: Image validation during reconciliation."""
    zero_jpg = mission_storage.root / "zero.jpg"
    zero_jpg.touch()

    corrupt_jpg = mission_storage.root / "corrupt.jpg"
    corrupt_jpg.write_text("this is not a valid jpeg")

    valid_jpg = mission_storage.root / "valid.jpg"
    img = np.zeros((10, 10, 3), dtype=np.uint8)
    cv2.imwrite(str(valid_jpg), img)

    mission_storage.reconcile_manifest()
    manifest = mission_storage.read_manifest()

    assert "zero.jpg" not in manifest["files"]
    assert "corrupt.jpg" not in manifest["files"]
    assert "valid.jpg" in manifest["files"]

    assert zero_jpg.exists()
    assert corrupt_jpg.exists()

def test_11_completed_mission_behavior(mission_storage):
    """TEST 11: Completed mission sync behavior intact."""
    metadata = {"status": "COMPLETED", "mission_id": mission_storage.mission_id}
    (mission_storage.root / "metadata.json").write_text(json.dumps(metadata))
    
    video_path = mission_storage.root / "video.mp4"
    video_path.write_text("dummy")
    
    mission_storage.reconcile_manifest()
    manifest = mission_storage.read_manifest()
    
    assert "video.mp4" in manifest["files"]

def test_12_recovery_required_video(mission_storage):
    """TEST 12: RECOVERY_REQUIRED missions do not sync incomplete video."""
    metadata = {"status": "RECOVERY_REQUIRED", "mission_id": mission_storage.mission_id}
    (mission_storage.root / "metadata.json").write_text(json.dumps(metadata))
    
    video_path = mission_storage.root / "video.mp4"
    video_path.write_text("dummy")
    
    mission_storage.reconcile_manifest()
    manifest = mission_storage.read_manifest()
    
    assert "video.mp4" not in manifest["files"]
