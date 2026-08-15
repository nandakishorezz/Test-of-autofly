"""Local synchronization queue worker.

Prepares mission data for future remote synchronization by validating file
completeness and calculating checksums in the background, without blocking
flight-critical threads.

This phase intentionally does NOT implement actual remote transport.
"""

import hashlib
import logging
import threading
import time
from pathlib import Path

from config import settings
from services.storage_service import storage_service, MissionStorage

logger = logging.getLogger(__name__)

_POLL_INTERVAL_S = 2.0


class SyncWorker:
    def __init__(self) -> None:
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        """Start the background sync worker."""
        if self._thread is not None and self._thread.is_alive():
            return
        
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, name="sync-worker", daemon=True)
        self._thread.start()
        logger.info("Local sync worker started.")

    def stop(self) -> None:
        """Stop the background sync worker."""
        if self._thread is None:
            return
        self._stop_event.set()
        self._thread.join(timeout=5.0)
        self._thread = None
        logger.info("Local sync worker stopped.")

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._process_queue()
            except Exception:
                logger.exception("Unexpected error in sync worker loop.")
            
            self._stop_event.wait(_POLL_INTERVAL_S)

    def _process_queue(self) -> None:
        """Scan all missions for QUEUED files and prepare them."""
        if not settings.MISSIONS_DIR.exists():
            return

        for entry in settings.MISSIONS_DIR.iterdir():
            if not entry.is_dir() or not (entry / "sync_manifest.json").exists():
                continue

            storage = MissionStorage(entry, entry.name, entry.name)
            preparing_files = storage.transition_queued_to_preparing()
            
            for file_entry in preparing_files:
                rel_path = file_entry["relative_path"]
                try:
                    self._prepare_file(storage.root / rel_path, file_entry)
                    storage.update_manifest_sync_status(
                        rel_path,
                        new_status="READY_FOR_SYNC",
                        checksum=file_entry["checksum"],
                        file_size=file_entry["file_size"]
                    )
                except Exception as e:
                    logger.error(f"Failed to prepare {rel_path}: {e}")
                    storage.update_manifest_sync_status(
                        rel_path,
                        new_status="QUEUED",
                        error=str(e)
                    )
                
                if self._stop_event.is_set():
                    return
                    
    def _prepare_file(self, full_path: Path, file_entry: dict) -> None:
        """Calculate the SHA-256 checksum to prepare the file for sync."""
        if not full_path.exists():
            raise FileNotFoundError(f"File vanished before preparation: {full_path}")
            
        sha256 = hashlib.sha256()
        with full_path.open("rb") as f:
            for chunk in iter(lambda: f.read(512 * 1024), b""):
                sha256.update(chunk)
                # Briefly yield to other threads during heavy hashing
                time.sleep(0.001) 
                
        file_entry["checksum"] = sha256.hexdigest()
        file_entry["file_size"] = full_path.stat().st_size
        file_entry["sync_status"] = "READY_FOR_SYNC"
        file_entry["error"] = None


# Module-level singleton
sync_worker = SyncWorker()
