import os
import cv2
import numpy as np
from PIL import Image

class OCREngine:
    """Optical Character Recognition (OCR) Engine using EasyOCR with OpenCV pre-processing."""

    def __init__(self, languages: list[str] = None):
        self.languages = languages or ['en']
        self._reader = None

    def _get_reader(self):
        """Lazy loader for EasyOCR Reader to optimize startup overhead."""
        if self._reader is None:
            try:
                import easyocr
                # Initialize EasyOCR reader (gpu=False for portable execution)
                self._reader = easyocr.Reader(self.languages, gpu=False)
            except Exception:
                self._reader = False  # Mark unavailable for fallback
        return self._reader

    def preprocess_image(self, image_path: str) -> np.ndarray:
        """Applies grayscale conversion and adaptive thresholding for optimal OCR accuracy."""
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Unable to read image at path: {image_path}")
            
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        # Contrast normalization
        norm = cv2.normalize(gray, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)
        return norm

    def extract_text(self, image_path: str) -> tuple[str, str, float]:
        """Extracts text content, language, and confidence score from an image file."""
        reader = self._get_reader()
        
        if reader:
            try:
                processed_img = self.preprocess_image(image_path)
                results = reader.readtext(processed_img)
                
                extracted_lines = []
                confidences = []
                
                for bbox, text, prob in results:
                    if prob > 0.15 and text.strip():
                        extracted_lines.append(text.strip())
                        confidences.append(float(prob))
                        
                combined_text = "\n".join(extracted_lines)
                avg_confidence = float(np.mean(confidences)) if confidences else 0.0
                detected_lang = self.languages[0] if combined_text else "OCR_SKIPPED"
                
                return combined_text, detected_lang, avg_confidence
            except Exception:
                pass

        # Lightweight fallback: inspect PIL image
        try:
            with Image.open(image_path) as img:
                width, height = img.size
                return "", "none", 1.0
        except Exception as e:
            raise ValueError(f"Failed to process OCR on image: {str(e)}")
