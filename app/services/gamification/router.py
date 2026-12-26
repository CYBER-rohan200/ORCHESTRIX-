"""
Gamification API Routes
Endpoints for XP, achievements, archetype evolution, leaderboards
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services.gamification.service import (
    gamification_service,
    AchievementCategory,
    ArchetypeTier
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/gamification", tags=["gamification"])


class XPAddRequest(BaseModel):
    student_id: int
    amount: int
    reason: str
    metadata: Optional[dict] = None


class StreakUpdateRequest(BaseModel):
    student_id: int
    streak_type: str  # "attendance", "login", etc.
    increment: bool = True


@router.get("/profile/{student_id}")
async def get_student_profile(student_id: int):
    """Get student's gamification profile"""
    try:
        profile = gamification_service.get_profile(student_id)
        return {
            "success": True,
            "data": {
                "student_id": profile.student_id,
                "total_xp": profile.total_xp,
                "level": profile.level,
                "progress_to_next_level": profile.progress_to_next_level(),
                "current_archetype": profile.current_archetype,
                "archetype_tier": profile.archetype_tier.value,
                "achievements_count": len(profile.achievements),
                "streaks": profile.streaks,
                "last_activity": profile.last_activity.isoformat() if profile.last_activity else None,
                "stats": profile.stats
            }
        }
    except Exception as e:
        logger.exception(f"Error getting profile for student {student_id}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/xp/add")
async def add_xp(request: XPAddRequest):
    """Add XP to student"""
    try:
        result = gamification_service.add_xp(
            request.student_id, request.amount, request.reason, request.metadata
        )
        return {"success": True, "data": result}
    except Exception as e:
        logger.exception("Error adding XP")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/achievements/{student_id}")
async def get_achievement_progress(student_id: int):
    """Get student's achievement progress"""
    try:
        progress = gamification_service.get_achievement_progress(student_id)
        return {"success": True, "data": progress}
    except Exception as e:
        logger.exception("Error getting achievement progress")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/archetype/{student_id}")
async def get_archetype_info(student_id: int):
    """Get student's archetype info and evolution path"""
    try:
        info = gamification_service.get_archetype_info(student_id)
        return {"success": True, "data": info}
    except Exception as e:
        logger.exception("Error getting archetype info")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/archetype/check-evolution/{student_id}")
async def check_archetype_evolution(student_id: int):
    """Check and trigger archetype evolution if criteria met"""
    try:
        result = gamification_service.check_archetype_evolution(student_id)
        if result is None:
            return {"success": True, "data": {"message": "No evolution path available"}}
        return {"success": True, "data": result}
    except Exception as e:
        logger.exception("Error checking archetype evolution")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/streaks/update")
async def update_streak(request: StreakUpdateRequest):
    """Update student streak"""
    try:
        gamification_service.update_streaks(request.student_id, request.streak_type, request.increment)
        return {"success": True, "message": f"Streak {request.streak_type} updated"}
    except Exception as e:
        logger.exception("Error updating streak")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/leaderboard")
async def get_leaderboard(limit: int = Query(10, ge=1, le=50)):
    """Get XP leaderboard"""
    try:
        leaderboard = gamification_service.get_leaderboard(limit)
        return {"success": True, "data": leaderboard}
    except Exception as e:
        logger.exception("Error getting leaderboard")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/achievements/categories")
async def get_achievement_categories():
    """Get all achievement categories"""
    return {
        "categories": [
            {"value": c.value, "label": c.value.title()}
            for c in AchievementCategory
        ]
    }


@router.get("/archetype/tiers")
async def get_archetype_tiers():
    """Get archetype tier definitions"""
    return {
        "tiers": [
            {"value": t.value, "label": t.value.title()}
            for t in ArchetypeTier
        ]
    }


@router.post("/achievements/check/{student_id}")
async def check_achievements(student_id: int, context: dict):
    """Manually check achievements for a student with given context"""
    try:
        unlocked = gamification_service.check_achievements(student_id, context)
        return {
            "success": True,
            "data": {
                "unlocked_count": len(unlocked),
                "achievements": [
                    {"id": a.id, "name": a.name, "icon": a.icon, "xp_reward": a.xp_reward}
                    for a in unlocked
                ]
            }
        }
    except Exception as e:
        logger.exception("Error checking achievements")
        raise HTTPException(status_code=500, detail=str(e))
