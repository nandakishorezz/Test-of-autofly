import os
import zipfile
import json
import uuid
import tempfile
from pathlib import Path
from typing import Dict, List, Any
from models.mission_package import MissionPackage, ImageMetadata

class MissionLoader:
    @staticmethod
    def load_from_zip(zip_path: str) -> MissionPackage:
        """Extracts a Mission Package zip and parses its contents."""
        temp_dir = os.path.join(tempfile.gettempdir(), f"mission_pkg_{uuid.uuid4().hex}")
        os.makedirs(temp_dir, exist_ok=True)
        
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)
            
        # Identify images recursively to handle nested folders
        images = []
        for root_dir, dirs, files in os.walk(temp_dir):
            for file in files:
                if file.lower().endswith(('.jpg', '.jpeg', '.png')):
                    images.append(os.path.join(root_dir, file))
                    
        # Parse metadata recursively as well
        metadata_path = None
        for root_dir, dirs, files in os.walk(temp_dir):
            if "metadata.json" in files:
                metadata_path = os.path.join(root_dir, "metadata.json")
                break
                
        metadata_dict: Dict[str, ImageMetadata] = {}
        if metadata_path and os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                raw_meta = json.load(f)
                for item in raw_meta:
                    if 'filename' in item:
                        metadata_dict[item['filename']] = ImageMetadata(**item)
                    
        # Load optional JSON files recursively
        telemetry = []
        frame_sync = []
        mission = {}
        
        for root_dir, dirs, files in os.walk(temp_dir):
            if "telemetry.json" in files:
                with open(os.path.join(root_dir, "telemetry.json"), 'r') as f:
                    telemetry = json.load(f)
            if "frame_sync.json" in files:
                with open(os.path.join(root_dir, "frame_sync.json"), 'r') as f:
                    frame_sync = json.load(f)
            if "mission.json" in files:
                with open(os.path.join(root_dir, "mission.json"), 'r') as f:
                    mission = json.load(f)
                
        return MissionPackage(
            images=images,
            metadata=metadata_dict,
            telemetry=telemetry,
            frame_sync=frame_sync,
            mission=mission,
            temp_dir=temp_dir
        )
