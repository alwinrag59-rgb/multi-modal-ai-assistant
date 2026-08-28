import cv2
import numpy as np
from PIL import Image

class ObjectDetector:
    """Object detection service identifying regions, visual entities, and bounding boxes."""

    def __init__(self):
        self._hf_detector = None

    def _get_hf_detector(self):
        """Lazy load HuggingFace object detection pipeline if available."""
        if self._hf_detector is None:
            try:
                from transformers import pipeline
                self._hf_detector = pipeline("object-detection", model="facebook/detr-resnet-50")
            except Exception:
                self._hf_detector = False
        return self._hf_detector

    def detect_objects(self, image_path: str) -> tuple[list[dict], float]:
        """Detects visual objects and returns labels, confidence, and bounding box coordinates."""
        hf_pipeline = self._get_hf_detector()
        
        if hf_pipeline:
            try:
                image = Image.open(image_path)
                results = hf_pipeline(image)
                width, height = image.size
                
                detected_objects = []
                confidences = []
                
                for item in results:
                    score = float(item.get("score", 0.0))
                    if score >= 0.3:
                        box = item.get("box", {})
                        # Normalize bounding box coordinates to floats between 0 and 1
                        xmin = round(box.get("xmin", 0) / width, 4)
                        ymin = round(box.get("ymin", 0) / height, 4)
                        xmax = round(box.get("xmax", width) / width, 4)
                        ymax = round(box.get("ymax", height) / height, 4)
                        
                        detected_objects.append({
                            "label": item.get("label", "object"),
                            "confidence": round(score, 4),
                            "bbox": [xmin, ymin, xmax, ymax]
                        })
                        confidences.append(score)
                        
                if detected_objects:
                    avg_conf = float(np.mean(confidences))
                    return detected_objects, round(avg_conf, 4)
            except Exception:
                pass

        # OpenCV Contour & Feature Analysis Fallback Engine
        return self._detect_contours_fallback(image_path)

    def _detect_contours_fallback(self, image_path: str) -> tuple[list[dict], float]:
        """Fallbacks to contour segmentation and spatial feature localization using OpenCV."""
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Unable to read image at path: {image_path}")

        height, width = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        _, thresh = cv2.threshold(blur, 60, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        detected_objects = []
        confidences = []
        min_area = (width * height) * 0.01  # Ignore noise smaller than 1% of total area

        for i, c in enumerate(contours):
            area = cv2.contourArea(c)
            if area > min_area:
                x, y, w, h = cv2.boundingRect(c)
                xmin = round(x / width, 4)
                ymin = round(y / height, 4)
                xmax = round((x + w) / width, 4)
                ymax = round((y + h) / height, 4)
                
                # Estimate object category label from geometry
                aspect_ratio = w / float(h)
                if 0.8 <= aspect_ratio <= 1.2:
                    label = "compact_object"
                elif aspect_ratio > 1.5:
                    label = "horizontal_structure"
                else:
                    label = "vertical_structure"
                    
                confidence = round(min(0.95, 0.5 + (area / (width * height))), 4)
                detected_objects.append({
                    "label": label,
                    "confidence": confidence,
                    "bbox": [xmin, ymin, xmax, ymax]
                })
                confidences.append(confidence)

        # Default fallback if image is smooth/uniform
        if not detected_objects:
            detected_objects.append({
                "label": "main_scene",
                "confidence": 0.90,
                "bbox": [0.0, 0.0, 1.0, 1.0]
            })
            confidences.append(0.90)

        avg_conf = float(np.mean(confidences))
        return detected_objects, round(avg_conf, 4)
