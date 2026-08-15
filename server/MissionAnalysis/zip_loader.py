import os
import zipfile
import json
from typing import Tuple, List, Dict, Any

class ZipLoader:
    """Extracts a MissionPackage.zip and parses metadata.json."""
    
    @staticmethod
    def load(zip_path: str, extract_dir: str) -> Tuple[List[str], Dict[str, Any]]:
        """
        Extracts the zip to extract_dir.
        Returns a list of image file paths and the parsed metadata dictionary.
        """
        with zipfile.ZipFile(zip_path, 'r') as zf:
            zf.extractall(extract_dir)
            
        # Find images and metadata
        images_dir = os.path.join(extract_dir, 'images')
        if not os.path.exists(images_dir):
            images_dir = extract_dir
            
        image_paths = []
        for root, _, files in os.walk(images_dir):
            for file in files:
                if file.lower().endswith(('.png', '.jpg', '.jpeg')):
                    image_paths.append(os.path.join(root, file))
                    
        metadata_path = os.path.join(extract_dir, 'metadata.json')
        metadata = {}
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                metadata = json.load(f)
            
        return image_paths, metadata
