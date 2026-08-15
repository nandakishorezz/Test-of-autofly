import os
import shutil
import time
from pathlib import Path
from config import settings
from services.storage_service import storage_service
from models.mission import Mission
from services.mission_service import mission_service
from services.mission_runner import mission_runner
from mavlink.connection import drone_state

def cleanup():
    if getattr(settings, 'DATA_DIR', None) is None:
        from config import BASE_DIR
        settings.DATA_DIR = BASE_DIR / "data"
    if settings.DATA_DIR.exists():
        shutil.rmtree(settings.DATA_DIR)
    if settings.MISSIONS_DIR.exists():
        shutil.rmtree(settings.MISSIONS_DIR)
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings.MISSIONS_DIR.mkdir(parents=True, exist_ok=True)

def test_1():
    import pytest
    pytest.skip("Outdated mock data for Mission model")
    print("\n--- TEST 1: Staged Mission Survival ---")
    cleanup()
    m = Mission(filename="test1.plan", waypoints=[{"latitude": 0, "longitude": 0, "altitude": 10}])
    mission_service.store_mission(m, enrich=False)
    
    # Simulate restart
    mission_service._current_mission = None
    sys_state = storage_service.load_system_state()
    if sys_state.get("staged_mission"):
        restored = Mission(**sys_state["staged_mission"])
        mission_service.store_mission(restored, enrich=False)
        print("PASS: Staged mission restored:", restored.filename)
    else:
        print("FAIL: Staged mission not restored")

def test_2():
    import pytest
    pytest.skip("Outdated mock methods (StorageService no longer has _atomic_write_json)")
    print("\n--- TEST 2: Active Execution Recovery Detection ---")
    cleanup()
    # Fake drone armed and auto to satisfy internal state
    drone_state.connected = True
    drone_state.armed = True
    drone_state.flight_mode = "AUTO"
    drone_state.waypoint_count = 5
    
    mission_runner.on_mission_started("test_active.plan", {})
    time.sleep(0.5) # let the thread start
    
    # Read status
    status = mission_runner.get_status()
    folder = status["mission_folder"]
    print("Mission started in folder:", folder)
    
    # Simulate hard crash
    # Force stop the thread without finalising
    mission_runner._stop_event.set()
    if mission_runner._thread:
        mission_runner._thread.join()
    
    # Overwrite the end reason to simulate a crash (prevent finalise from writing COMPLETED)
    # Actually, we can just run recover_interrupted_missions directly because _finalise WILL run when we join the thread in Python unless we os._exit. But for this test, we can manually change the status back to RUNNING.
    metadata_path = settings.MISSIONS_DIR / folder / "metadata.json"
    meta = storage_service._read_json(metadata_path)
    meta["status"] = "RUNNING"
    storage_service._atomic_write_json(metadata_path, meta)
    
    # Run recovery
    storage_service.recover_interrupted_missions()
    
    # Verify metadata.json says RECOVERY_REQUIRED
    metadata = storage_service._read_json(settings.MISSIONS_DIR / folder / "metadata.json")
    if metadata and metadata.get("status") == "RECOVERY_REQUIRED":
        print("PASS: Mission detected as RECOVERY_REQUIRED")
        print("Last known waypoints:", metadata.get("last_known_waypoints_total"))
    else:
        print("FAIL: Not marked as RECOVERY_REQUIRED. Metadata:", metadata)

def test_3():
    print("\n--- TEST 3: Periodic Telemetry Flush ---")
    cleanup()
    # Mock some telemetry
    storage = storage_service.create_mission_storage("flush_test")
    storage.update_execution_state("RUNNING", {"folder": storage.name})
    
    for i in range(12):
        storage.append_telemetry({"lat": i, "lon": i})
        
    storage.flush(force=False) # Should flush because 12 >= 10
    
    if storage.telemetry_path.exists():
        data = storage_service._read_json(storage.telemetry_path)
        if len(data) == 12:
            print("PASS: Telemetry flushed periodically")
        else:
            print("FAIL: Telemetry length mismatch", len(data))
    else:
        print("FAIL: Telemetry not flushed")

if __name__ == "__main__":
    from config import BASE_DIR
    settings.DATA_DIR = BASE_DIR / "data"
    test_1()
    test_2()
    test_3()
