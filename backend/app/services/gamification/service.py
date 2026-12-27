"""
Gamification Service - Learning DNA Evolution, Achievements, XP System
Tracks student progress, unlocks achievements, evolves Learning DNA archetypes
"""

import json
import logging
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from db import supabase
from app.core.websockets.manager import manager, EventType

logger = logging.getLogger(__name__)

DATA_DIR = Path("data/gamification")
DATA_DIR.mkdir(parents=True, exist_ok=True)


class AchievementCategory(str, Enum):
    ATTENDANCE = "attendance"
    ACADEMIC = "academic"
    ENGAGEMENT = "engagement"
    SOCIAL = "social"
    STREAK = "streak"
    MASTERY = "mastery"
    SPECIAL = "special"


class ArchetypeTier(str, Enum):
    BASE = "base"
    EVOLVED = "evolved"
    MASTER = "master"
    LEGENDARY = "legendary"


@dataclass
class Achievement:
    id: str
    name: str
    description: str
    category: AchievementCategory
    xp_reward: int
    icon: str
    requirement: Dict[str, Any]
    tier: int = 1
    hidden: bool = False


@dataclass
class StudentAchievement:
    student_id: int
    achievement_id: str
    earned_at: datetime
    progress: float = 1.0
    notified: bool = False


@dataclass
class StudentProfile:
    student_id: int
    total_xp: int = 0
    level: int = 1
    current_archetype: str = "balanced-adaptive"
    archetype_tier: ArchetypeTier = ArchetypeTier.BASE
    evolution_history: List[Dict[str, Any]] = field(default_factory=list)
    achievements: List[str] = field(default_factory=list)
    streaks: Dict[str, int] = field(default_factory=dict)
    last_activity: Optional[datetime] = None
    stats: Dict[str, Any] = field(default_factory=dict)

    def xp_for_next_level(self) -> int:
        return int(100 * (1.5 ** (self.level - 1)))

    def progress_to_next_level(self) -> float:
        current_level_xp = sum(int(100 * (1.5 ** (l - 1))) for l in range(1, self.level))
        next_level_xp = current_level_xp + self.xp_for_next_level()
        return min(1.0, (self.total_xp - current_level_xp) / (next_level_xp - current_level_xp))


ACHIEVEMENTS = {
    "attendance_streak_3": Achievement(
        id="attendance_streak_3", name="Consistent Learner",
        description="Attend 3 days in a row", category=AchievementCategory.STREAK,
        xp_reward=50, icon="🔥", requirement={"attendance_streak": 3}
    ),
    "attendance_streak_7": Achievement(
        id="attendance_streak_7", name="Week Warrior",
        description="Perfect attendance for a full week", category=AchievementCategory.STREAK,
        xp_reward=150, icon="🏆", requirement={"attendance_streak": 7}
    ),
    "attendance_streak_30": Achievement(
        id="attendance_streak_30", name="Monthly Master",
        description="Perfect attendance for 30 days", category=AchievementCategory.STREAK,
        xp_reward=500, icon="👑", requirement={"attendance_streak": 30}
    ),
    "attendance_95_percent": Achievement(
        id="attendance_95_percent", name="Attendance Champion",
        description="Maintain 95%+ attendance for a month", category=AchievementCategory.ATTENDANCE,
        xp_reward=200, icon="✅", requirement={"monthly_attendance": 95}
    ),
    "marks_improvement_10": Achievement(
        id="marks_improvement_10", name="Rising Star",
        description="Improve average marks by 10%", category=AchievementCategory.ACADEMIC,
        xp_reward=200, icon="📈", requirement={"marks_improvement": 10}
    ),
    "marks_improvement_20": Achievement(
        id="marks_improvement_20", name="Academic Phoenix",
        description="Improve average marks by 20%", category=AchievementCategory.ACADEMIC,
        xp_reward=400, icon="🔥", requirement={"marks_improvement": 20}
    ),
    "perfect_score": Achievement(
        id="perfect_score", name="Perfectionist",
        description="Score 100% on an assignment", category=AchievementCategory.MASTERY,
        xp_reward=100, icon="💯", requirement={"perfect_assignment": True}
    ),
    "all_assignments_month": Achievement(
        id="all_assignments_month", name="Completionist",
        description="Submit all assignments on time for a month", category=AchievementCategory.ACADEMIC,
        xp_reward=300, icon="📋", requirement={"monthly_submission_rate": 100}
    ),
    "login_streak_7": Achievement(
        id="login_streak_7", name="Daily Explorer",
        description="Log in 7 days in a row", category=AchievementCategory.ENGAGEMENT,
        xp_reward=100, icon="🗓️", requirement={"login_streak": 7}
    ),
    "resource_explorer": Achievement(
        id="resource_explorer", name="Knowledge Seeker",
        description="Access 50+ learning resources", category=AchievementCategory.ENGAGEMENT,
        xp_reward=150, icon="📚", requirement={"resources_accessed": 50}
    ),
    "forum_contributor": Achievement(
        id="forum_contributor", name="Community Helper",
        description="Post 10 helpful forum responses", category=AchievementCategory.SOCIAL,
        xp_reward=200, icon="💬", requirement={"forum_posts": 10}
    ),
    "first_certificate": Achievement(
        id="first_certificate", name="DNA Discovered",
        description="Generate your first Learning DNA certificate", category=AchievementCategory.SPECIAL,
        xp_reward=250, icon="🧬", requirement={"certificates_generated": 1}
    ),
    "archetype_evolved": Achievement(
        id="archetype_evolved", name="Evolved Learner",
        description="Evolve your Learning DNA archetype", category=AchievementCategory.SPECIAL,
        xp_reward=500, icon="✨", requirement={"archetype_evolved": True}
    ),
    "help_peer": Achievement(
        id="help_peer", name="Mentor",
        description="Help a peer improve their marks", category=AchievementCategory.SOCIAL,
        xp_reward=300, icon="🤝", requirement={"peer_helped": True}
    ),
    "parent_engaged": Achievement(
        id="parent_engaged", name="Family Support",
        description="Parent engages with 10+ notifications", category=AchievementCategory.SOCIAL,
        xp_reward=150, icon="👨‍👩‍👧‍👦", requirement={"parent_interactions": 10}
    ),
}

ARCHETYPE_EVOLUTION = {
    "Innovator": {
        ArchetypeTier.EVOLVED: "Visionary Innovator",
        ArchetypeTier.MASTER: "Master Creator",
        ArchetypeTier.LEGENDARY: "Legendary Pioneer"
    },
    "Analytical Explorer": {
        ArchetypeTier.EVOLVED: "Deep Analyst",
        ArchetypeTier.MASTER: "Master Strategist",
        ArchetypeTier.LEGENDARY: "Legendary Sage"
    },
    "Creative Builder": {
        ArchetypeTier.EVOLVED: "Creative Architect",
        ArchetypeTier.MASTER: "Master Artisan",
        ArchetypeTier.LEGENDARY: "Legendary Maker"
    },
    "Strategic Thinker": {
        ArchetypeTier.EVOLVED: "Strategic Planner",
        ArchetypeTier.MASTER: "Master Tactician",
        ArchetypeTier.LEGENDARY: "Legendary Grandmaster"
    },
    "Systems Solver": {
        ArchetypeTier.EVOLVED: "Systems Architect",
        ArchetypeTier.MASTER: "Master Engineer",
        ArchetypeTier.LEGENDARY: "Legendary Systems Sage"
    },
    "balanced-adaptive": {
        ArchetypeTier.EVOLVED: "Adaptive Learner",
        ArchetypeTier.MASTER: "Versatile Master",
        ArchetypeTier.LEGENDARY: "Legendary Polymath"
    },
    "analytical-structured": {
        ArchetypeTier.EVOLVED: "Structured Analyst",
        ArchetypeTier.MASTER: "Master Organizer",
        ArchetypeTier.LEGENDARY: "Legendary Architect"
    },
    "expressive-collaborative": {
        ArchetypeTier.EVOLVED: "Collaborative Leader",
        ArchetypeTier.MASTER: "Master Facilitator",
        ArchetypeTier.LEGENDARY: "Legendary Connector"
    },
    "applied-practical": {
        ArchetypeTier.EVOLVED: "Practical Innovator",
        ArchetypeTier.MASTER: "Master Practitioner",
        ArchetypeTier.LEGENDARY: "Legendary Problem Solver"
    },
}


class GamificationService:
    def __init__(self):
        self._profiles: Dict[int, StudentProfile] = {}
        self._load_profiles()

    def _load_profiles(self):
        try:
            response = supabase.table("student_gamification").select("*").execute()
            for row in (response.data or []):
                profile = StudentProfile(
                    student_id=row["student_id"],
                    total_xp=row.get("total_xp", 0),
                    level=row.get("level", 1),
                    current_archetype=row.get("current_archetype", "balanced-adaptive"),
                    archetype_tier=ArchetypeTier(row.get("archetype_tier", "base")),
                    evolution_history=row.get("evolution_history", []),
                    achievements=row.get("achievements", []),
                    streaks=row.get("streaks", {}),
                    last_activity=datetime.fromisoformat(row["last_activity"]) if row.get("last_activity") else None,
                    stats=row.get("stats", {})
                )
                self._profiles[row["student_id"]] = profile
            logger.info(f"Loaded {len(self._profiles)} gamification profiles")
        except Exception as e:
            logger.warning(f"Could not load gamification profiles: {e}")

    def _save_profile(self, profile: StudentProfile):
        try:
            payload = {
                "student_id": profile.student_id,
                "total_xp": profile.total_xp,
                "level": profile.level,
                "current_archetype": profile.current_archetype,
                "archetype_tier": profile.archetype_tier.value,
                "evolution_history": profile.evolution_history,
                "achievements": profile.achievements,
                "streaks": profile.streaks,
                "last_activity": profile.last_activity.isoformat() if profile.last_activity else None,
                "stats": profile.stats,
                "updated_at": datetime.utcnow().isoformat()
            }
            supabase.table("student_gamification").upsert(payload).execute()
        except Exception as e:
            logger.error(f"Failed to save gamification profile: {e}")

    def get_profile(self, student_id: int) -> StudentProfile:
        if student_id not in self._profiles:
            archetype = self._get_current_archetype(student_id)
            self._profiles[student_id] = StudentProfile(
                student_id=student_id, current_archetype=archetype
            )
        return self._profiles[student_id]

    def _get_current_archetype(self, student_id: int) -> str:
        try:
            response = supabase.table("learning_profiles").select("learning_archetype").eq("student_id", student_id).order("created_at", desc=True).limit(1).execute()
            if response.data:
                return response.data[0].get("learning_archetype", "balanced-adaptive")
        except Exception:
            pass
        return "balanced-adaptive"

    def add_xp(self, student_id: int, amount: int, reason: str, metadata: Optional[Dict] = None) -> Dict[str, Any]:
        profile = self.get_profile(student_id)
        old_level = profile.level
        profile.total_xp += amount
        profile.last_activity = datetime.utcnow()
        profile.stats["total_xp_earned"] = profile.stats.get("total_xp_earned", 0) + amount
        profile.stats[f"xp_from_{reason}"] = profile.stats.get(f"xp_from_{reason}", 0) + amount

        leveled_up = False
        while profile.total_xp >= self._xp_for_level(profile.level + 1):
            profile.level += 1
            leveled_up = True

        self._save_profile(profile)

        result = {
            "xp_gained": amount, "total_xp": profile.total_xp,
            "level": profile.level, "leveled_up": leveled_up,
            "reason": reason, "progress_to_next": profile.progress_to_next_level()
        }

        import asyncio
        asyncio.create_task(manager.broadcast_to_student_rooms(
            student_ids=[student_id], event=EventType.XP_GAINED, data=result
        ))

        if leveled_up:
            asyncio.create_task(manager.broadcast_to_student_rooms(
                student_ids=[student_id], event=EventType.NOTIFICATION,
                data={"type": "level_up", "new_level": profile.level,
                      "message": f"🎉 Level Up! You're now Level {profile.level}!"}
            ))

        return result

    def _xp_for_level(self, level: int) -> int:
        return sum(int(100 * (1.5 ** (l - 1))) for l in range(1, level))

    def check_achievements(self, student_id: int, context: Dict[str, Any]) -> List[Achievement]:
        profile = self.get_profile(student_id)
        unlocked = []

        for ach_id, achievement in ACHIEVEMENTS.items():
            if ach_id in profile.achievements:
                continue
            if self._check_requirement(achievement, context, profile):
                unlocked.append(achievement)
                profile.achievements.append(ach_id)
                profile.total_xp += achievement.xp_reward
                profile.stats["achievements_unlocked"] = profile.stats.get("achievements_unlocked", 0) + 1

                import asyncio
                asyncio.create_task(manager.broadcast_to_student_rooms(
                    student_ids=[student_id], event=EventType.ACHIEVEMENT_UNLOCKED,
                    data={"achievement": {"id": achievement.id, "name": achievement.name,
                                          "description": achievement.description, "icon": achievement.icon,
                                          "xp_reward": achievement.xp_reward, "category": achievement.category.value},
                          "total_xp": profile.total_xp}
                ))

        if unlocked:
            self._save_profile(profile)
        return unlocked

    def _check_requirement(self, achievement: Achievement, context: Dict, profile: StudentProfile) -> bool:
        req = achievement.requirement

        if "attendance_streak" in req:
            return context.get("attendance_streak", 0) >= req["attendance_streak"]
        if "login_streak" in req:
            return context.get("login_streak", 0) >= req["login_streak"]
        if "monthly_attendance" in req:
            return context.get("monthly_attendance", 0) >= req["monthly_attendance"]
        if "monthly_submission_rate" in req:
            return context.get("monthly_submission_rate", 0) >= req["monthly_submission_rate"]
        if "marks_improvement" in req:
            return context.get("marks_improvement", 0) >= req["marks_improvement"]
        if "resources_accessed" in req:
            return context.get("resources_accessed", 0) >= req["resources_accessed"]
        if "forum_posts" in req:
            return context.get("forum_posts", 0) >= req["forum_posts"]
        if "certificates_generated" in req:
            return context.get("certificates_generated", 0) >= req["certificates_generated"]
        if "parent_interactions" in req:
            return context.get("parent_interactions", 0) >= req["parent_interactions"]
        if "perfect_assignment" in req and req["perfect_assignment"]:
            return context.get("perfect_assignment", False)
        if "peer_helped" in req and req["peer_helped"]:
            return context.get("peer_helped", False)
        if "archetype_evolved" in req and req["archetype_evolved"]:
            return context.get("archetype_evolved", False)
        return False

    def check_archetype_evolution(self, student_id: int) -> Optional[Dict[str, Any]]:
        profile = self.get_profile(student_id)
        current = profile.current_archetype
        current_tier = profile.archetype_tier

        evolution_path = ARCHETYPE_EVOLUTION.get(current, {})
        if not evolution_path:
            return None

        tiers = [ArchetypeTier.EVOLVED, ArchetypeTier.MASTER, ArchetypeTier.LEGENDARY]
        try:
            current_idx = tiers.index(current_tier)
            next_tier = tiers[current_idx + 1] if current_idx + 1 < len(tiers) else None
        except ValueError:
            next_tier = ArchetypeTier.EVOLVED

        if not next_tier or next_tier not in evolution_path:
            return None

        criteria = self._get_evolution_criteria(current, next_tier)
        context = self._get_evolution_context(student_id)

        if self._meets_evolution_criteria(criteria, context):
            new_archetype = evolution_path[next_tier]
            old_archetype = profile.current_archetype

            profile.current_archetype = new_archetype
            profile.archetype_tier = next_tier
            profile.evolution_history.append({
                "from": old_archetype, "to": new_archetype,
                "tier": next_tier.value, "date": datetime.utcnow().isoformat(),
                "criteria_met": criteria
            })
            profile.total_xp += 500
            if "archetype_evolved" not in profile.achievements:
                profile.achievements.append("archetype_evolved")

            self._save_profile(profile)

            import asyncio
            asyncio.create_task(manager.broadcast_to_student_rooms(
                student_ids=[student_id], event=EventType.ARCHETYPE_EVOLVED,
                data={"old_archetype": old_archetype, "new_archetype": new_archetype,
                      "tier": next_tier.value,
                      "message": f"🧬 Your Learning DNA has evolved: {old_archetype} → {new_archetype}!"}
            ))

            return {"evolved": True, "old_archetype": old_archetype,
                    "new_archetype": new_archetype, "tier": next_tier.value, "xp_awarded": 500}

        return {"evolved": False, "next_tier": next_tier.value if next_tier else None, "criteria": criteria}

    def _get_evolution_criteria(self, archetype: str, target_tier: ArchetypeTier) -> Dict[str, Any]:
        base_criteria = {
            ArchetypeTier.EVOLVED: {"min_level": 5, "min_achievements": 3, "min_xp": 1000},
            ArchetypeTier.MASTER: {"min_level": 15, "min_achievements": 10, "min_xp": 5000},
            ArchetypeTier.LEGENDARY: {"min_level": 30, "min_achievements": 20, "min_xp": 20000}
        }
        specific = {
            "Innovator": {"creative_projects": 5}, "Analytical Explorer": {"analyses_completed": 10},
            "Creative Builder": {"projects_built": 5}, "Strategic Thinker": {"strategies_documented": 5},
            "Systems Solver": {"systems_modeled": 3}
        }
        criteria = base_criteria.get(target_tier, {}).copy()
        if archetype in specific:
            criteria.update(specific[archetype])
        return criteria

    def _get_evolution_context(self, student_id: int) -> Dict[str, Any]:
        profile = self.get_profile(student_id)
        return {
            "level": profile.level, "total_xp": profile.total_xp,
            "achievements_count": len(profile.achievements),
            "creative_projects": profile.stats.get("creative_projects", 0),
            "analyses_completed": profile.stats.get("analyses_completed", 0),
            "projects_built": profile.stats.get("projects_built", 0),
            "strategies_documented": profile.stats.get("strategies_documented", 0),
            "systems_modeled": profile.stats.get("systems_modeled", 0)
        }

    def _meets_evolution_criteria(self, criteria: Dict, context: Dict) -> bool:
        for key, required in criteria.items():
            if context.get(key, 0) < required:
                return False
        return True

    def update_streaks(self, student_id: int, streak_type: str, increment: bool = True):
        profile = self.get_profile(student_id)
        if increment:
            profile.streaks[streak_type] = profile.streaks.get(streak_type, 0) + 1
        else:
            profile.streaks[streak_type] = 0
        self._save_profile(profile)

        context = {f"{streak_type}_streak": profile.streaks.get(streak_type, 0)}
        self.check_achievements(student_id, context)

    def get_leaderboard(self, limit: int = 10) -> List[Dict[str, Any]]:
        profiles = sorted(self._profiles.values(), key=lambda p: p.total_xp, reverse=True)
        return [{"rank": i + 1, "student_id": p.student_id, "level": p.level,
                 "total_xp": p.total_xp, "archetype": p.current_archetype,
                 "archetype_tier": p.archetype_tier.value, "achievements": len(p.achievements)}
                for i, p in enumerate(profiles[:limit])]

    def get_achievement_progress(self, student_id: int) -> Dict[str, Any]:
        profile = self.get_profile(student_id)
        earned = set(profile.achievements)
        progress = {"earned": [], "in_progress": [], "locked": []}

        for ach_id, achievement in ACHIEVEMENTS.items():
            ach_data = {"id": achievement.id, "name": achievement.name,
                        "description": achievement.description, "icon": achievement.icon,
                        "xp_reward": achievement.xp_reward, "category": achievement.category.value}
            if ach_id in earned:
                ach_data["earned"] = True
                progress["earned"].append(ach_data)
            else:
                ach_data["earned"] = False
                progress["in_progress"].append(ach_data)
        return progress

    def get_archetype_info(self, student_id: int) -> Dict[str, Any]:
        profile = self.get_profile(student_id)
        current = profile.current_archetype
        tier = profile.archetype_tier
        evolution_path = ARCHETYPE_EVOLUTION.get(current, {})

        return {"current_archetype": current, "current_tier": tier.value,
                "evolution_path": {t.value: name for t, name in evolution_path.items()},
                "next_evolution": self._get_next_evolution_info(current, tier),
                "evolution_history": profile.evolution_history}

    def _get_next_evolution_info(self, archetype: str, current_tier: ArchetypeTier) -> Optional[Dict]:
        evolution_path = ARCHETYPE_EVOLUTION.get(archetype, {})
        tiers = [ArchetypeTier.EVOLVED, ArchetypeTier.MASTER, ArchetypeTier.LEGENDARY]
        try:
            current_idx = tiers.index(current_tier)
            next_tier = tiers[current_idx + 1] if current_idx + 1 < len(tiers) else None
        except ValueError:
            next_tier = ArchetypeTier.EVOLVED
        if next_tier and next_tier in evolution_path:
            criteria = self._get_evolution_criteria(archetype, next_tier)
            return {"tier": next_tier.value, "name": evolution_path[next_tier], "criteria": criteria}
        return None


gamification_service = GamificationService()
