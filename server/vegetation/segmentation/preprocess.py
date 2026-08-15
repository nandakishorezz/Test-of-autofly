import cv2
import numpy as np
import torch

def preprocess_image(image: np.ndarray, image_size: int = 512) -> torch.Tensor:
    """Preprocess image for FastSCNN without albumentations overhead."""
    # Convert BGR to RGB if needed (assuming input from cv2)
    if len(image.shape) == 3 and image.shape[2] == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    
    # Resize
    resized = cv2.resize(image, (image_size, image_size))
    
    # Normalize with ImageNet stats
    img_float = resized.astype(np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    
    img_norm = (img_float - mean) / std
    
    # HWC to CHW
    img_chw = img_norm.transpose((2, 0, 1))
    
    # Convert to Tensor
    tensor = torch.from_numpy(img_chw)
    return tensor
