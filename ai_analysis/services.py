"""
FoodGuard AI — AI Analysis Service.

Architecture
------------
AIAnalysisService is a clean abstraction layer that separates the view
from any analysis implementation.

The service exposes one public method:
    analyze_food_report(food_report)

It always upserts the AIAnalysis record (update-or-create) so repeated
calls update the existing row rather than inserting duplicates.

Current backend
---------------
MobileNetV3-Small inference uses trained artifacts from FOOD_QUALITY_MODEL_DIR.
When those artifacts or inference dependencies are unavailable, analysis is
explicitly rejected with MODEL_NOT_AVAILABLE; no placeholder result is saved.

Terminology
-----------
Results are a PRELIMINARY VISUAL ASSESSMENT only.
They do NOT constitute:
  - scientific food-safety certification
  - proof of contamination
  - evidence of restaurant wrongdoing

No external APIs.  No retraining.  No datasets.  No OCR.
"""

import logging
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from food_reports.models import FoodReport
from ai_analysis.models import AIAnalysis

logger = logging.getLogger("foodguard")

# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class AnalysisError(Exception):
    """Raised when an analysis cannot proceed."""

    code = "ANALYSIS_FAILED"


class ModelNotAvailableError(AnalysisError):
    """Raised when no usable trained inference model is configured."""

    code = "MODEL_NOT_AVAILABLE"

    def __init__(self):
        super().__init__(
            "A trained food-quality model is not available on this server. "
            "AI analysis cannot be completed; the report remains available for human review."
        )

# ---------------------------------------------------------------------------
# Model-artifact paths (used to detect whether real model exists)
# Sourced from FOOD_QUALITY_MODEL_DIR (env-configurable; see settings.py).
# ---------------------------------------------------------------------------

_MODEL_DIR = Path(settings.FOOD_QUALITY_MODEL_DIR)
_MODEL_PT     = _MODEL_DIR / "model.pt"
_LABEL_MAP    = _MODEL_DIR / "label_map.json"
_TRAIN_CFG    = _MODEL_DIR / "train_config.json"


# ---------------------------------------------------------------------------
# Base service
# ---------------------------------------------------------------------------

class AIAnalysisService:
    """
    Public interface for food-report AI analysis.

    Uses the configured trained model. Missing artifacts or runtime
    dependencies are reported as MODEL_NOT_AVAILABLE, never as a prediction.
    """

    def analyze_food_report(self, food_report: FoodReport) -> AIAnalysis:
        self._validate(food_report)
        if not self._has_model_artifacts():
            raise ModelNotAvailableError()

        analysis, _ = AIAnalysis.objects.update_or_create(
            food_report=food_report,
            defaults={"status": AIAnalysis.Status.PROCESSING},
        )

        try:
            result = self._run_analysis(food_report)
            analysis.status      = AIAnalysis.Status.COMPLETED
            analysis.risk        = result["risk"]
            analysis.confidence  = result["confidence"]
            analysis.concerns    = result["concerns"]
            analysis.message     = result["message"]
            analysis.model_name  = result["model_name"]
            analysis.model_version = result["model_version"]
            analysis.analyzed_at = timezone.now()
            analysis.save()

            from notifications.models import Notification
            from notifications.services import NotificationService
            NotificationService().notify(
                recipient=food_report.customer,
                event_type=Notification.EventType.AI_ANALYSIS_COMPLETED,
                message=f"AI analysis is ready for your report \"{food_report.title}\".",
                related_report=food_report,
            )
        except ModelNotAvailableError as exc:
            analysis.status = AIAnalysis.Status.FAILED
            analysis.message = str(exc)
            analysis.save(update_fields=["status", "message", "updated_at"])
            raise
        except Exception as exc:
            # Log full detail server-side only — never expose internal
            # exception text, file paths, or stack traces to the API client
            # or persist them in a field the client can read back.
            logger.exception(
                "AI analysis failed for food_report_id=%s", food_report.pk
            )
            safe_message = (
                "AI analysis could not be completed due to an internal error. "
                "Please try again later."
            )
            analysis.status  = AIAnalysis.Status.FAILED
            analysis.message = safe_message
            analysis.save()
            raise AnalysisError(safe_message) from exc

        return analysis

    def _validate(self, food_report: FoodReport) -> None:
        if not food_report.image:
            raise AnalysisError(
                "This food report does not have an attached image. "
                "Please upload an image before requesting AI analysis."
            )

    def _run_analysis(self, food_report: FoodReport) -> dict:
        """
        Dispatch to the configured real model or report it unavailable.
        Subclasses may override this method.
        """
        if not self._has_model_artifacts():
            raise ModelNotAvailableError()
        try:
            return _run_real_analysis(food_report)
        except (ImportError, ModuleNotFoundError) as exc:
            raise ModelNotAvailableError() from exc

    @staticmethod
    def _has_model_artifacts() -> bool:
        return (
            _MODEL_PT.is_file()
            and _LABEL_MAP.is_file()
            and _TRAIN_CFG.is_file()
        )


# ---------------------------------------------------------------------------
# Real-model analysis helper (called when artifacts exist)
# ---------------------------------------------------------------------------

def _run_real_analysis(food_report: FoodReport) -> dict:
    """
    Call the inference engine with the report's image path.
    Translates the inference engine's output into the canonical
    result dict expected by AIAnalysisService.
    """
    from ai_analysis.inference import run_inference

    # Resolve absolute image path from Django ImageField
    image_path = food_report.image.path

    result = run_inference(image_path)

    return {
        "food":          result["predicted_class"],
        "risk":          result["risk"],
        "confidence":    result["confidence"],
        "concerns":      result["concerns"],
        "message":       result["message"],
        "model_name":    result["model_name"],
        "model_version": result["model_version"],
    }
