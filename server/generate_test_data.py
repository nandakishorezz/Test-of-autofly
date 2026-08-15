import cv2
import numpy as np
import json
import time

def create_synthetic_data(video_path, telemetry_path, num_frames=30):
    # Video
    fps = 30
    width = 1280
    height = 720
    out = cv2.VideoWriter(video_path, cv2.VideoWriter_fourcc(*'mp4v'), fps, (width, height))
    
    telemetry = []
    
    for i in range(num_frames):
        # Create a frame with a brown background (dirt)
        frame = np.full((height, width, 3), (40, 60, 100), dtype=np.uint8)
        
        # Add a moving green patch (vegetation)
        cx = int(width/2 + (i - num_frames/2) * 10)
        cy = int(height/2 + (i - num_frames/2) * 5)
        
        # Draw green vegetation
        cv2.circle(frame, (cx, cy), 50, (0, 200, 0), -1)
        
        out.write(frame)
        
        # Telemetry
        telemetry.append({
            "timestamp": time.time() + i/fps,
            "latitude": 37.7749 + i*0.00001,
            "longitude": -122.4194 + i*0.00001,
            "altitude": 30.0,
            "heading": 0.0,
            "yaw": 0.0,
            "pitch": -90.0,
            "roll": 0.0
        })
        
    out.release()
    
    with open(telemetry_path, 'w') as f:
        json.dump(telemetry, f, indent=2)

if __name__ == "__main__":
    create_synthetic_data("test_video.mp4", "test_telemetry.json")
