import logging
import cv2
import numpy as np
import torch
from pathlib import Path

from .config import DEVICE, NUM_CLASSES
from .model import FastSCNN
from .preprocess import preprocess_image

logger = logging.getLogger(__name__)

class SegmentationEngine:
    def __init__(self):
        self.device = torch.device(DEVICE)
        self.model = FastSCNN(num_classes=NUM_CLASSES)
        
        # Load weights
        model_path = Path(__file__).parent / "best_model.pth"
        if model_path.exists():
            checkpoint = torch.load(str(model_path), map_location=self.device)
            # Handle if the dict has 'model_state_dict' or is just the raw weights
            if 'model_state_dict' in checkpoint:
                self.model.load_state_dict(checkpoint['model_state_dict'])
            else:
                self.model.load_state_dict(checkpoint)
            logger.info("FastSCNN model loaded successfully on %s.", self.device)
        else:
            logger.error(f"Model weights not found at {model_path}")
            
        self.model.to(self.device)
        self.model.eval()
        
    def predict(self, image: np.ndarray):
        """
        Runs inference on the image.
        Returns:
            binary_mask: 1 for vegetation (class 1, 2) and 0 for background.
            prob_map: Probability heatmap of the predictions (normalized to 0-255).
        """
        orig_h, orig_w = image.shape[:2]
        
        # Preprocess
        tensor = preprocess_image(image).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            output = self.model(tensor)
            
            # Binary prediction
            pred_mask = torch.argmax(output, dim=1).squeeze(0).cpu().numpy().astype(np.uint8)
            
            # Probability for vegetation (sum of class 1 and 2 if available, or just max prob)
            # Applying softmax to get probabilities
            probs = torch.nn.functional.softmax(output, dim=1).squeeze(0).cpu().numpy()
            
        # Resize mask back to original image dimensions
        pred_original_size = cv2.resize(pred_mask, (orig_w, orig_h), interpolation=cv2.INTER_NEAREST)
        
        # Binary vegetation mask (Class 1 and 2 are Vegetation, Class 0 is Background)
        binary_mask = np.isin(pred_original_size, [1, 2]).astype(np.uint8)
        
        # Calculate vegetation confidence (probability of Class 0)
        # FastSCNN returns shape (C, H, W)
        veg_prob = probs[0, :, :]
            
        # Resize prob map
        veg_prob_resized = cv2.resize(veg_prob, (orig_w, orig_h), interpolation=cv2.INTER_LINEAR)
        prob_map = (np.clip(veg_prob_resized, 0, 1) * 255).astype(np.uint8)
        
        return binary_mask, prob_map
