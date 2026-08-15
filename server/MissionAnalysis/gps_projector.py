import json
import math
import os
from typing import List, Dict, Any
from config import settings

class GPSProjector:
    """Projects pixel centroids to Latitude/Longitude offline."""
    
    @staticmethod
    def project(detections_path: str, metadata_path: str, output_path: str, img_w: int, img_h: int) -> None:
        with open(detections_path, 'r') as f:
            detections = json.load(f)
            
        with open(metadata_path, 'r') as f:
            metadata = json.load(f)
            
        # Create a lookup for metadata by basename
        meta_lookup = {}
        if "images" in metadata:
            for img_meta in metadata["images"]:
                basename = os.path.basename(img_meta["filename"])
                meta_lookup[basename] = img_meta
                
        hfov = settings.CAMERA_HFOV_DEG
        vfov = settings.CAMERA_VFOV_DEG
        
        projected = []
        for det in detections:
            img_name = det["image"]
            if img_name not in meta_lookup:
                continue
                
            meta = meta_lookup[img_name]
            lat = meta["latitude"]
            lon = meta["longitude"]
            alt = meta["altitude_rel"]
            heading = meta["heading_deg"]
            cam_orient = meta.get("camera_orientation_deg", -90.0)
            
            cx, cy = det["centroid"]
            area_px = det["area_px"]
            
            # Ground footprint dimensions
            dist_x = 2 * alt * math.tan(math.radians(hfov) / 2)
            dist_y = 2 * alt * math.tan(math.radians(vfov) / 2)
            
            gsd_x = dist_x / img_w
            gsd_y = dist_y / img_h
            
            dx_px = cx - img_w / 2.0
            dy_px = cy - img_h / 2.0
            
            # Image plane to ground (Top of image = forward if orientation=0)
            y_fwd = -dy_px * gsd_y
            x_right = dx_px * gsd_x
            
            # Rotate by drone heading + camera mount orientation
            yaw_rad = math.radians(heading + cam_orient)
            d_north = y_fwd * math.cos(yaw_rad) - x_right * math.sin(yaw_rad)
            d_east = y_fwd * math.sin(yaw_rad) + x_right * math.cos(yaw_rad)
            
            # Convert offset to degrees
            r_earth = 6378137.0
            lat_rad = math.radians(lat)
            delta_lat = math.degrees(d_north / r_earth)
            delta_lon = math.degrees(d_east / (r_earth * math.cos(lat_rad)))
            
            area_m2 = area_px * (gsd_x * gsd_y)
            
            projected.append({
                "id": det["id"],
                "image": img_name,
                "latitude": round(lat + delta_lat, 7),
                "longitude": round(lon + delta_lon, 7),
                "severity": det["severity"],
                "area_m2": round(area_m2, 4)
            })
            
        with open(output_path, 'w') as f:
            json.dump(projected, f, indent=2)
