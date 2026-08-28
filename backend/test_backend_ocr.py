import sys
import traceback
from app.services.vision.ocr_engine import OCREngine
from app.services.vision.object_detector import ObjectDetector
from app.services.vision.scene_captioner import SceneCaptioner

IMAGE_PATH = "/app/uploads/1fe7f506-bdb0-42f1-9e6f-15cf9e8e1e3d/2026/08/d0ae6783-21b6-4417-9293-e84d394afbaa.png"

def test_ocr():
    print("Testing OCR...")
    ocr = OCREngine()
    try:
        # Check if reader is loaded
        reader = ocr._get_reader()
        print(f"Reader initialized: {reader is not False}")
        
        # Test preprocessing
        processed = ocr.preprocess_image(IMAGE_PATH)
        print(f"Preprocessed shape: {processed.shape}")
        
        # Run OCR
        text, lang, conf = ocr.extract_text(IMAGE_PATH)
        print(f"OCR Success! Text: {repr(text)}, Lang: {lang}, Conf: {conf}")
    except Exception as e:
        print("OCR Failed!")
        traceback.print_exc()

def test_object_detection():
    print("\nTesting Object Detection...")
    od = ObjectDetector()
    try:
        detector = od._get_hf_detector()
        print(f"HF Detector initialized: {detector is not False}")
        
        objs, conf = od.detect_objects(IMAGE_PATH)
        print(f"Detection Success! Found {len(objs)} objects. Avg conf: {conf}")
        print(f"Objects: {objs}")
    except Exception as e:
        print("Object Detection Failed!")
        traceback.print_exc()

def test_scene_captioning():
    print("\nTesting Scene Captioning...")
    sc = SceneCaptioner()
    try:
        pipeline = sc._get_caption_pipeline()
        print(f"Caption Pipeline initialized: {pipeline is not False}")
        
        desc, cap, conf = sc.generate_scene_understanding(IMAGE_PATH, [])
        print(f"Captioning Success! Description: {desc}\nCaption: {cap}\nConf: {conf}")
    except Exception as e:
        print("Scene Captioning Failed!")
        traceback.print_exc()

if __name__ == "__main__":
    test_ocr()
    test_object_detection()
    test_scene_captioning()
