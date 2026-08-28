import os
import json
import uuid
from sqlalchemy.orm import Session

from app.core.exceptions import APIException
from app.models.models import UploadedFile, ImageAnalysis
from app.repositories.upload_repository import UploadRepository
from app.repositories.analysis_repository import AnalysisRepository
from app.services.vision.ocr_engine import OCREngine
from app.services.vision.object_detector import ObjectDetector
from app.services.vision.scene_captioner import SceneCaptioner
from app.services.vision.metadata_extractor import MetadataExtractor

class ImageAnalysisService:
    """Orchestrator coordinating the modular Image Understanding Engine pipeline."""

    def __init__(self):
        self.ocr_engine = OCREngine()
        self.object_detector = ObjectDetector()
        self.scene_captioner = SceneCaptioner()
        self.metadata_extractor = MetadataExtractor()
        self.analysis_repo = AnalysisRepository()
        self.upload_repo = UploadRepository()

    def analyze_image(self, db: Session, user_id: uuid.UUID, upload_id: uuid.UUID) -> ImageAnalysis:
        """Executes the visual analysis pipeline on an uploaded file and saves structured JSON to DB."""
        # 1. Fetch uploaded file metadata record
        upload_record = self.upload_repo.get_by_id(db, upload_id)
        if not upload_record:
            raise APIException(status_code=404, message="Uploaded file not found.")

        # 2. Enforce owner authorization
        if upload_record.user_id != user_id:
            raise APIException(status_code=403, message="Access denied: You do not own this file.")

        # 3. Verify physical file existence
        file_path = upload_record.storage_path
        if not os.path.exists(file_path):
            raise APIException(status_code=404, message="Physical file missing on server storage.")

        try:
            # 4. Step 1: OCR Extraction & Language Detection
            try:
                ocr_text, detected_lang, ocr_conf = self.ocr_engine.extract_text(file_path)
            except Exception:
                ocr_text, detected_lang, ocr_conf = "", "OCR_SKIPPED", 0.0

            # 5. Step 2: Object Detection & Bounding Boxes
            try:
                detected_objects, obj_conf = self.object_detector.detect_objects(file_path)
            except Exception:
                detected_objects, obj_conf = [], 0.0

            # 6. Step 3 & 4: Scene Understanding & Captioning
            try:
                scene_desc, caption, scene_conf = self.scene_captioner.generate_scene_understanding(
                    file_path, detected_objects
                )
            except Exception:
                scene_desc, caption, scene_conf = "Scene analysis unavailable.", "Visual image payload.", 0.5

            # 7. Step 5: Metadata Extraction (Colors, Orientation, Quality Score)
            try:
                dominant_colors = self.metadata_extractor.extract_dominant_colors(file_path)
                orientation = self.metadata_extractor.detect_orientation(file_path)
                quality_score = self.metadata_extractor.calculate_quality_score(file_path)
            except Exception:
                dominant_colors, orientation, quality_score = [], 0, 1.0

            # 8. Compute combined overall confidence score
            overall_conf = round(float((ocr_conf + obj_conf + scene_conf) / 3.0), 4)

            # 9. Formulate DB record
            analysis_record = ImageAnalysis(
                upload_id=upload_id,
                ocr_text=ocr_text if ocr_text else None,
                detected_language=detected_lang if detected_lang not in ("none", None) else None,
                objects_json=json.dumps(detected_objects),
                scene_description=scene_desc,
                caption=caption,
                dominant_colors=json.dumps(dominant_colors),
                orientation_degrees=orientation,
                quality_score=quality_score,
                confidence=overall_conf,
                status="completed"
            )

            # 10. Persist or update record in database
            saved_record = self.analysis_repo.create_or_update(db, analysis_record)

            # 11. Index visual attributes into Vector Search for hybrid retrieval
            try:
                from app.services.retrieval.indexing_pipeline import IndexingPipeline
                pipeline = IndexingPipeline()
                objects_list = [o["label"] for o in detected_objects] if detected_objects else []
                dominant_colors_str = ", ".join(dominant_colors) if dominant_colors else ""
                
                content_to_index = (
                    f"Image filename: {upload_record.original_filename}\n"
                    f"Scene Caption: {caption}\n"
                    f"Scene Description: {scene_desc}\n"
                    f"Objects detected: {', '.join(objects_list)}\n"
                    f"Dominant colors: {dominant_colors_str}\n"
                    f"Visual Attributes - aspect ratio: {round(upload_record.width / upload_record.height, 2) if upload_record.height else 1.0}, "
                    f"quality: {quality_score}, orientation: {orientation}\n"
                    f"Extracted OCR Text: {ocr_text}"
                )
                
                pipeline.index_content(
                    db=db,
                    user_id=user_id,
                    source_type="image_analysis",
                    source_id=saved_record.id,
                    title=f"Visual Analysis - {upload_record.original_filename}",
                    content=content_to_index,
                    metadata={
                        "upload_id": str(upload_id),
                        "caption": caption,
                        "objects": objects_list,
                        "colors": dominant_colors,
                        "quality_score": quality_score
                    }
                )
            except Exception as e:
                # Non-blocking indexing
                pass

            return saved_record
        except Exception as e:
            try:
                failed_record = ImageAnalysis(
                    upload_id=upload_id,
                    scene_description=f"Analysis failed: {str(e)}",
                    caption="Analysis failed.",
                    objects_json="[]",
                    dominant_colors="[]",
                    status="failed"
                )
                self.analysis_repo.create_or_update(db, failed_record)
            except Exception:
                pass
            raise e

    def get_analysis(self, db: Session, user_id: uuid.UUID, upload_id: uuid.UUID) -> ImageAnalysis:
        """Retrieves existing structured image analysis. Enforces ownership check."""
        upload_record = self.upload_repo.get_by_id(db, upload_id)
        if not upload_record:
            raise APIException(status_code=404, message="Uploaded file not found.")

        if upload_record.user_id != user_id:
            raise APIException(status_code=403, message="Access denied: You do not own this file.")

        analysis_record = self.analysis_repo.get_by_upload_id(db, upload_id)
        if not analysis_record:
            raise APIException(
                status_code=404,
                message="Image analysis not found. Please trigger /analyze endpoint first."
            )

        return analysis_record
