import json
import math
import numpy as np
from sklearn.cluster import DBSCAN
from typing import List, Dict, Any

class ClusteringStage:
    """Performs geographic DBSCAN clustering on projected targets."""
    
    @staticmethod
    def cluster(projected_path: str, output_path: str, cluster_report_path: str, eps_meters: float = 1.5) -> None:
        with open(projected_path, 'r') as f:
            targets = json.load(f)
            
        if not targets:
            with open(output_path, 'w') as f:
                json.dump([], f)
            return
            
        # Convert lat/lon to radians for haversine
        coords = np.array([
            [math.radians(t["latitude"]), math.radians(t["longitude"])]
            for t in targets
        ])
        
        # Earth radius in meters
        r_earth = 6371000.0
        eps_rad = eps_meters / r_earth
        
        clustering = DBSCAN(eps=eps_rad, min_samples=1, metric='haversine').fit(coords)
        labels = clustering.labels_
        
        unique_labels = set(labels)
        inspection_targets = []
        cluster_id = 1
        
        for k in unique_labels:
            if k == -1:
                continue
                
            class_member_mask = (labels == k)
            members = [t for idx, t in enumerate(targets) if class_member_mask[idx]]
            
            center_lat = np.mean([t["latitude"] for t in members])
            center_lon = np.mean([t["longitude"] for t in members])
            
            avg_sev = np.mean([t["severity"] for t in members])
            avg_area = np.mean([t["area_m2"] for t in members])
            images_contributing = list(set([t["image"] for t in members]))
            
            # Simple offline confidence metric
            det_count = len(members)
            c_count = min(1.0, 0.5 + (det_count - 1) * 0.25)
            c_area = min(1.0, avg_area / 0.5) # assume 0.5m2 is high confidence
            confidence = (0.6 * c_count) + (0.4 * c_area)
            
            inspection_targets.append({
                "cluster_id": cluster_id,
                "latitude": round(center_lat, 7),
                "longitude": round(center_lon, 7),
                "severity": round(avg_sev, 6),
                "confidence": round(confidence * 100, 2),
                "area_m2": round(avg_area, 4),
                "images": images_contributing
            })
            cluster_id += 1
            
        with open(output_path, 'w') as f:
            json.dump(inspection_targets, f, indent=2)
            
        report = {
            "total_targets": len(targets),
            "merged_clusters": len(inspection_targets),
            "eps_meters": eps_meters
        }
        with open(cluster_report_path, 'w') as f:
            json.dump(report, f, indent=2)
