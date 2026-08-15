import json
import logging
import os
import uuid
from pathlib import Path

from config import BASE_DIR

logger = logging.getLogger(__name__)

class IdentityService:
    def __init__(self) -> None:
        self.data_dir = BASE_DIR / "data"
        self.identity_path = self.data_dir / "agent_identity.json"
        self._identity = None
        self._load_or_generate_identity()

    def _load_or_generate_identity(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        if self.identity_path.exists():
            try:
                with open(self.identity_path, "r") as f:
                    data = json.load(f)
                    
                if "agent_id" not in data:
                    raise ValueError("Missing agent_id in identity file")
                
                self._identity = data
                logger.info("Loaded agent identity: %s", self._identity.get("agent_id"))
                return
            except Exception as e:
                logger.error("Failed to parse identity file %s: %s", self.identity_path, e)
                # Fail safely: do NOT generate a new identity if one exists but is malformed
                raise RuntimeError(f"Identity file exists but is malformed: {e}")

        # Generation
        agent_id = f"DRONAI-{uuid.uuid4()}"
        self._identity = {
            "agent_id": agent_id,
            "display_name": "DronAI Agent",
            "identity_version": 1
        }
        
        # Atomic write
        tmp_path = self.identity_path.with_suffix(".tmp")
        try:
            with open(tmp_path, "w") as f:
                json.dump(self._identity, f, indent=2)
            os.replace(tmp_path, self.identity_path)
            logger.info("Generated and persisted new agent identity: %s", agent_id)
        except Exception as e:
            logger.error("Failed to write identity file %s: %s", self.identity_path, e)
            if tmp_path.exists():
                tmp_path.unlink()
            raise RuntimeError(f"Failed to persist new identity: {e}")

    def get_identity(self) -> dict:
        """Returns the stable, permanent agent identity metadata."""
        if self._identity is None:
            raise RuntimeError("Agent identity not loaded")
        return self._identity.copy()

identity_service = IdentityService()
