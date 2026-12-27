"""
Predictive Analytics API Routes
Endpoints for risk prediction, heatmaps, and intervention management
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel

from app.services.predictive.service import (
    get_predictive_service,
    PredictionResult,
    RiskLevel,
    InterventionType
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/predictive", tags=["predictive"])


class PredictionResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class HeatmapResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class InterventionFeedback(BaseModel):
    student_id: int
    intervention_applied: str
    outcome: str  # "improved", "no_change", "worsened"
    notes: Optional[str] = None


@router.get("/risk/{student_id}", response_model=PredictionResponse)
async def get_student_risk(student_id: int):
    """Get risk prediction for a single student"""
    try:
        prediction = get_predictive_service().predict_risk(student_id)
        if not prediction:
            raise HTTPException(status_code=404, detail="Student not found or insufficient data")

        return PredictionResponse(success=True, data=prediction.to_dict())
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error predicting risk for student {student_id}")
        return PredictionResponse(success=False, error=str(e))


@router.get("/risk/batch", response_model=PredictionResponse)
async def get_batch_risk(student_ids: str = Query(..., description="Comma-separated student IDs")):
    """Get risk predictions for multiple students"""
    try:
        ids = [int(s.strip()) for s in student_ids.split(",") if s.strip()]
        predictions = get_predictive_service().predict_batch(ids)

        return PredictionResponse(success=True, data={
            "predictions": [p.to_dict() for p in predictions],
            "count": len(predictions)
        })
    except Exception as e:
        logger.exception("Error in batch risk prediction")
        return PredictionResponse(success=False, error=str(e))


@router.get("/heatmap", response_model=HeatmapResponse)
async def get_risk_heatmap(
    student_ids: Optional[str] = Query(None, description="Comma-separated student IDs (optional, defaults to all)"),
    grade: Optional[int] = Query(None, description="Filter by grade level")
):
    """Get risk heatmap for dashboard visualization"""
    try:
        if student_ids:
            ids = [int(s.strip()) for s in student_ids.split(",") if s.strip()]
        else:
            # Fetch all active students from database
            from db import supabase
            response = supabase.table("users").select("id").eq("role", "student").eq("is_active", True).execute()
            ids = [r["id"] for r in (response.data or [])]

        if grade:
            # Filter by grade (would need grade column or metadata)
            pass

        heatmap = get_predictive_service().get_risk_heatmap(ids)
        return HeatmapResponse(success=True, data=heatmap)
    except Exception as e:
        logger.exception("Error generating risk heatmap")
        return HeatmapResponse(success=False, error=str(e))


@router.post("/intervention/feedback")
async def submit_intervention_feedback(feedback: InterventionFeedback):
    """Submit feedback on intervention outcome for model improvement"""
    try:
        get_predictive_service().retrain_with_feedback(feedback.student_id, {
            "intervention_applied": feedback.intervention_applied,
            "outcome": feedback.outcome,
            "notes": feedback.notes
        })
        return {"success": True, "message": "Feedback recorded for model improvement"}
    except Exception as e:
        logger.exception("Error recording intervention feedback")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/interventions/types")
async def get_intervention_types():
    """Get list of available intervention types"""
    return {
        "interventions": [
            {"value": i.value, "label": i.value.replace("_", " ").title()}
            for i in InterventionType
        ]
    }


@router.get("/risk-levels")
async def get_risk_levels():
    """Get risk level definitions"""
    return {
        "levels": [
            {"value": r.value, "label": r.value.title(), "color": _risk_color(r)}
            for r in RiskLevel
        ]
    }


def _risk_color(level: RiskLevel) -> str:
    colors = {
        RiskLevel.LOW: "#10b981",
        RiskLevel.MEDIUM: "#f59e0b",
        RiskLevel.HIGH: "#ef4444",
        RiskLevel.CRITICAL: "#991b1b"
    }
    return colors.get(level, "#6b7280")


@router.post("/retrain")
async def trigger_retrain(background: bool = True):
    """Trigger model retraining (admin only)"""
    # In production, add authentication
    try:
        if background:
            # Would run in background task
            import asyncio
            asyncio.create_task(_retrain_background())
            return {"success": True, "message": "Retraining started in background"}
        else:
            get_predictive_service()._train_models()
            get_predictive_service()._save_models()
            return {"success": True, "message": "Models retrained and saved"}
    except Exception as e:
        logger.exception("Error during retrain")
        raise HTTPException(status_code=500, detail=str(e))


async def _retrain_background():
    """Background retraining task"""
    try:
        get_predictive_service()._train_models()
        get_predictive_service()._save_models()
        logger.info("Background retraining completed")
    except Exception as e:
        logger.error(f"Background retraining failed: {e}")
