"""
AR DNA Visualization API Routes
Endpoints for generating and viewing AR Learning DNA scenes
"""

import json
import logging
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.services.ar_dna.service import ar_dna_service, ARScene

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ar-dna", tags=["ar-dna"])

# Templates
TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


class GenerateSceneRequest(BaseModel):
    student_id: int
    student_name: str
    learning_profile: dict
    scores: dict


@router.post("/generate")
async def generate_ar_scene(request: GenerateSceneRequest, req: Request):
    """Generate AR scene for a student's Learning DNA"""
    try:
        base_url = str(req.base_url).rstrip("/")
        scene = ar_dna_service.generate_ar_scene(
            student_id=request.student_id,
            student_name=request.student_name,
            learning_profile=request.learning_profile,
            scores=request.scores,
            base_url=base_url
        )

        return {"success": True, "data": {
            "scene_id": scene.id,
            "student_id": scene.student_id,
            "student_name": scene.student_name,
            "archetype": scene.archetype,
            "qr_code_url": scene.qr_code_data,
            "expires_at": scene.expires_at.isoformat() if scene.expires_at else None,
            "created_at": scene.created_at.isoformat()
        }}
    except Exception as e:
        logger.exception("Error generating AR scene")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/scene/{scene_id}")
async def get_ar_scene(scene_id: str):
    """Get AR scene data for Three.js viewer"""
    try:
        scene = ar_dna_service.get_scene(scene_id)
        if not scene:
            raise HTTPException(status_code=404, detail="Scene not found")

        return {"success": True, "data": {
            "scene_id": scene.id,
            "student_name": scene.student_name,
            "archetype": scene.archetype,
            "scores": scene.scores,
            "strengths": scene.strengths,
            "growth_areas": scene.growth_areas,
            "confidence_score": scene.confidence_score,
            "scene_data": scene.scene_data,
            "qr_code_url": scene.qr_code_data
        }}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error getting AR scene")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/student/{student_id}")
async def get_student_scenes(student_id: int):
    """Get all AR scenes for a student"""
    try:
        scenes = ar_dna_service.get_student_scenes(student_id)
        return {"success": True, "data": [
            {"scene_id": s.id, "archetype": s.archetype, "qr_code_url": s.qr_code_data,
             "created_at": s.created_at.isoformat(), "expires_at": s.expires_at.isoformat() if s.expires_at else None}
            for s in scenes
        ]}
    except Exception as e:
        logger.exception("Error getting student AR scenes")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/view/{scene_id}", response_class=HTMLResponse)
async def view_ar_scene(scene_id: str, request: Request):
    """Serve the AR viewer HTML page using Jinja2 template"""
    try:
        scene = ar_dna_service.get_scene(scene_id)
        if not scene:
            return HTMLResponse(content="<h1>Scene not found</h1>", status_code=404)

        # Prepare template data
        visual_theme = scene.scene_data.get("visual_theme", {})
        archetype_color = visual_theme.get("color", "#6366f1")
        archetype_secondary_color = visual_theme.get("secondary_color", "#818cf8")
        confidence_percent = int(scene.confidence_score * 100)

        # Generate strengths/growth HTML
        strengths_html = "".join(f'<div class="sg-item">{s}</div>' for s in scene.strengths[:3])
        growth_html = "".join(f'<div class="sg-item">{g}</div>' for g in scene.growth_areas[:2])

        scene_json = json.dumps(scene.scene_data)

        return templates.TemplateResponse("ar_viewer.html", {
            "request": request,
            "student_name": scene.student_name,
            "archetype": scene.archetype,
            "archetype_color": archetype_color,
            "archetype_secondary_color": archetype_secondary_color,
            "confidence_percent": confidence_percent,
            "strengths_html": strengths_html,
            "growth_html": growth_html,
            "scene_json": scene_json
        })

    except Exception as e:
        logger.exception("Error serving AR viewer")
        return HTMLResponse(content=f"<h1>Error loading AR viewer</h1><p>{str(e)}</p>", status_code=500)
