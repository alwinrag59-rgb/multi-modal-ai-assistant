import json
import uuid
from sqlalchemy.orm import Session

from app.models.models import (
    ValidationSession,
    ValidatedClaim,
    CitationRecord,
    ValidationWarning
)
from app.repositories.validation_repository import ValidationRepository
from app.services.reasoning.context_builder import ReasoningContextBuilder
from app.services.reasoning.reasoning_engine import ReasoningEngine
from app.services.ambiguity.ambiguity_analyzer import AmbiguityAnalyzer
from app.services.validation.providers.validation_provider import RuleBasedValidationProvider

class ResponseValidator:
    """Response Validation Pipeline Coordinator."""

    def __init__(self):
        self.context_builder = ReasoningContextBuilder()
        self.reasoning_engine = ReasoningEngine()
        self.ambiguity_analyzer = AmbiguityAnalyzer()
        self.provider = RuleBasedValidationProvider()
        self.repo = ValidationRepository()

    def validate_pipeline(
        self,
        db: Session,
        user_id: uuid.UUID,
        query: str,
        reasoning_result: dict | None = None,
        ambiguity_result: dict | None = None,
        reasoning_session_id: uuid.UUID | None = None,
        ambiguity_session_id: uuid.UUID | None = None,
        conversation_id: uuid.UUID | None = None,
        image_upload_ids: list[uuid.UUID] | None = None
    ) -> dict:
        """Runs complete response validation pipeline and persists audit records."""
        # 1. Execute or fetch ReasoningResult
        if not reasoning_result:
            reasoning_result = self.reasoning_engine.run_reasoning_pipeline(
                db=db,
                user_id=user_id,
                query=query,
                conversation_id=conversation_id,
                image_upload_ids=image_upload_ids
            )
            if not reasoning_session_id and reasoning_result.get("trace_id"):
                try:
                    reasoning_session_id = uuid.UUID(reasoning_result["trace_id"])
                except Exception:
                    pass

        # 2. Execute or fetch AmbiguityResult
        if not ambiguity_result:
            ambiguity_result = self.ambiguity_analyzer.analyze_ambiguity(
                db=db,
                user_id=user_id,
                query=query,
                reasoning_result=reasoning_result,
                reasoning_session_id=reasoning_session_id,
                conversation_id=conversation_id,
                image_upload_ids=image_upload_ids
            )
            if not ambiguity_session_id and ambiguity_result.get("session_id"):
                try:
                    ambiguity_session_id = uuid.UUID(ambiguity_result["session_id"])
                except Exception:
                    pass

        # 3. Build context
        context = self.context_builder.build_context(
            db=db,
            user_id=user_id,
            query=query,
            conversation_id=conversation_id,
            image_upload_ids=image_upload_ids
        )
        evidence = context.get("evidence", [])

        # 4. Execute validation checks
        val_res = self.provider.validate_response(
            reasoning_result=reasoning_result,
            ambiguity_result=ambiguity_result,
            evidence=evidence,
            context=context
        )

        status_cat = val_res.get("status", "VALID")
        overall_conf = float(val_res.get("overall_confidence", 1.0))
        validated_claims = val_res.get("validated_claims", [])
        unsupported_claims = val_res.get("unsupported_claims", [])
        citations = val_res.get("citations", [])
        warnings = val_res.get("warnings", [])

        # 5. Persist ValidationSession DB record
        session = ValidationSession(
            user_id=user_id,
            reasoning_session_id=reasoning_session_id,
            ambiguity_session_id=ambiguity_session_id,
            status=status_cat,
            overall_confidence=overall_conf,
            result_json="{}"
        )
        session = self.repo.create_session(db, session)

        # 6. Persist claims, citations, and warnings
        db_claims = []
        for c in validated_claims:
            db_claims.append(ValidatedClaim(
                session_id=session.id,
                claim_text=c["claim_text"],
                is_supported=True,
                confidence=float(c.get("confidence", 1.0))
            ))
        for c in unsupported_claims:
            db_claims.append(ValidatedClaim(
                session_id=session.id,
                claim_text=c["claim_text"],
                is_supported=False,
                confidence=float(c.get("confidence", 0.0))
            ))
        if db_claims:
            self.repo.create_claims(db, db_claims)

        db_citations = []
        for cit in citations:
            try:
                sid = uuid.UUID(cit["source_id"])
            except Exception:
                sid = uuid.uuid4()
            db_citations.append(CitationRecord(
                session_id=session.id,
                source_type=cit["source_type"],
                source_id=sid,
                citation_text=cit["citation_text"]
            ))
        if db_citations:
            self.repo.create_citations(db, db_citations)

        db_warnings = []
        for w in warnings:
            db_warnings.append(ValidationWarning(
                session_id=session.id,
                warning_type=w["warning_type"],
                message=w["message"],
                severity=w.get("severity", "medium")
            ))
        if db_warnings:
            self.repo.create_warnings(db, db_warnings)

        # 7. Construct final JSON result
        result = {
            "status": status_cat,
            "overall_confidence": overall_conf,
            "validated_claims": validated_claims,
            "unsupported_claims": unsupported_claims,
            "citations": citations,
            "warnings": warnings,
            "trace_id": str(session.id)
        }

        session.result_json = json.dumps(result)
        db.commit()

        return result
