"""
Learning Path API Routes
Endpoints for generating and managing adaptive learning paths
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services.learning_path.service import (
    adaptive_path_generator,
    LearningPath,
    NodeType,
    DifficultyLevel
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/learning-paths", tags=["learning-paths"])


class GeneratePathRequest(BaseModel):
    student_id: int
    goal_node_id: str
    start_node_ids: List[str] = []
    max_hours_per_week: float = 5.0
    weeks: int = 8


class UpdateProgressRequest(BaseModel):
    path_id: str
    completed_node_id: str


@router.post("/generate")
async def generate_learning_path(request: GeneratePathRequest):
    """Generate a personalized learning path for a student"""
    try:
        # If no start nodes provided, find nodes matching student's current level
        start_nodes = request.start_node_ids
        if not start_nodes:
            # Get beginner nodes in the same subject as goal
            goal_node = adaptive_path_generator.graph.get_node(request.goal_node_id)
            if goal_node:
                all_nodes = adaptive_path_generator.graph.get_all_nodes()
                start_nodes = [
                    n.id for n in all_nodes
                    if n.subject == goal_node.subject
                    and n.difficulty == DifficultyLevel.BEGINNER
                    and n.node_type == NodeType.CONCEPT
                ][:3]

        path = adaptive_path_generator.find_path(
            student_id=request.student_id,
            start_node_ids=start_nodes,
            goal_node_id=request.goal_node_id,
            max_hours_per_week=request.max_hours_per_week,
            weeks=request.weeks
        )

        if not path:
            raise HTTPException(status_code=404, detail="Could not generate path (goal node not found or no valid path)")

        return {"success": True, "data": {
            "id": path.id,
            "student_id": path.student_id,
            "goal": path.goal,
            "goal_node_id": path.goal_node_id,
            "total_estimated_hours": path.total_estimated_hours,
            "nodes_count": len(path.nodes),
            "weekly_plan": path.weekly_plan,
            "milestones": path.milestones,
            "adapted_for_archetype": path.adapted_for_archetype,
            "created_at": path.created_at.isoformat()
        }}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error generating learning path")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/student/{student_id}")
async def get_student_paths(student_id: int):
    """Get all learning paths for a student"""
    try:
        paths = adaptive_path_generator.get_student_paths(student_id)
        return {"success": True, "data": [
            {
                "id": p.id,
                "goal": p.goal,
                "goal_node_id": p.goal_node_id,
                "status": p.status,
                "progress": p.progress,
                "total_estimated_hours": p.total_estimated_hours,
                "nodes_count": len(p.nodes),
                "current_node_index": p.current_node_index,
                "created_at": p.created_at.isoformat(),
                "adapted_for_archetype": p.adapted_for_archetype
            }
            for p in paths
        ]}
    except Exception as e:
        logger.exception("Error getting student paths")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{path_id}")
async def get_path(path_id: str):
    """Get a specific learning path"""
    try:
        paths = adaptive_path_generator.get_student_paths(0)  # Will filter by ID in service
        path = next((p for p in paths if p.id == path_id), None)
        if not path:
            # Try direct DB query
            from db import supabase
            response = supabase.table("learning_paths").select("*").eq("id", path_id).execute()
            if not response.data:
                raise HTTPException(status_code=404, detail="Path not found")
            row = response.data[0]
            path = LearningPath(
                id=row["id"], student_id=row["student_id"], goal=row["goal"],
                goal_node_id=row["goal_node_id"],
                nodes=[LearningNode(**n) for n in row.get("nodes", [])],
                total_estimated_hours=row.get("total_estimated_hours", 0),
                weekly_plan=row.get("weekly_plan", []), milestones=row.get("milestones", []),
                created_at=datetime.fromisoformat(row["created_at"]),
                status=row.get("status", "active"), progress=row.get("progress", 0),
                current_node_index=row.get("current_node_index", 0),
                adapted_for_archetype=row.get("adapted_for_archetype", ""),
                metadata=row.get("metadata", {})
            )

        return {"success": True, "data": {
            "id": path.id,
            "student_id": path.student_id,
            "goal": path.goal,
            "goal_node_id": path.goal_node_id,
            "total_estimated_hours": path.total_estimated_hours,
            "nodes": [{"id": n.id, "title": n.title, "node_type": n.node_type.value,
                       "difficulty": n.difficulty.value, "estimated_hours": n.estimated_hours,
                       "prerequisites": n.prerequisites} for n in path.nodes],
            "weekly_plan": path.weekly_plan,
            "milestones": path.milestones,
            "status": path.status,
            "progress": path.progress,
            "current_node_index": path.current_node_index,
            "adapted_for_archetype": path.adapted_for_archetype,
            "created_at": path.created_at.isoformat()
        }}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error getting path")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/progress")
async def update_progress(request: UpdateProgressRequest):
    """Update progress when student completes a node"""
    try:
        path = adaptive_path_generator.update_progress(request.path_id, request.completed_node_id)
        if not path:
            raise HTTPException(status_code=404, detail="Path not found or node not in path")

        return {"success": True, "data": {
            "path_id": path.id,
            "progress": path.progress,
            "status": path.status,
            "current_node_index": path.current_node_index,
            "completed_node": request.completed_node_id
        }}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error updating progress")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{path_id}/next-steps")
async def get_next_steps(path_id: str):
    """Get recommended next steps for a path"""
    try:
        # Get path to find student_id
        from db import supabase
        response = supabase.table("learning_paths").select("student_id").eq("id", path_id).execute()
        if not response.data:
            raise HTTPException(status_code=404, detail="Path not found")

        student_id = response.data[0]["student_id"]
        recommendations = adaptive_path_generator.recommend_next_steps(student_id)

        return {"success": True, "data": recommendations}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error getting next steps")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph/nodes")
async def get_graph_nodes(
    subject: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    node_type: Optional[str] = Query(None)
):
    """Get nodes from the knowledge graph"""
    try:
        nodes = adaptive_path_generator.graph.get_all_nodes()

        if subject:
            nodes = [n for n in nodes if n.subject.lower() == subject.lower()]
        if difficulty:
            nodes = [n for n in nodes if n.difficulty.value == difficulty.lower()]
        if node_type:
            nodes = [n for n in nodes if n.node_type.value == node_type.lower()]

        return {"success": True, "data": [
            {"id": n.id, "title": n.title, "description": n.description,
             "node_type": n.node_type.value, "subject": n.subject,
             "grade_level": n.grade_level, "difficulty": n.difficulty.value,
             "estimated_hours": n.estimated_hours, "prerequisites": n.prerequisites,
             "learning_objectives": n.learning_objectives, "tags": n.tags,
             "xp_reward": n.xp_reward}
            for n in nodes
        ]}
    except Exception as e:
        logger.exception("Error getting graph nodes")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph/node/{node_id}")
async def get_node(node_id: str):
    """Get a specific node with its connections"""
    try:
        node = adaptive_path_generator.graph.get_node(node_id)
        if not node:
            raise HTTPException(status_code=404, detail="Node not found")

        prereqs = adaptive_path_generator.graph.get_prerequisites(node_id)
        next_nodes = adaptive_path_generator.graph.get_next_nodes(node_id)

        return {"success": True, "data": {
            "node": {"id": node.id, "title": node.title, "description": node.description,
                     "node_type": node.node_type.value, "subject": node.subject,
                     "grade_level": node.grade_level, "difficulty": node.difficulty.value,
                     "estimated_hours": node.estimated_hours, "prerequisites": node.prerequisites,
                     "learning_objectives": node.learning_objectives, "tags": node.tags,
                     "resources": node.resources, "xp_reward": node.xp_reward},
            "prerequisites": [{"id": n.id, "title": n.title} for n in prereqs],
            "next_nodes": [{"id": n.id, "title": n.title} for n in next_nodes]
        }}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error getting node")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/node-types")
async def get_node_types():
    return {"types": [{"value": n.value, "label": n.value.title()} for n in NodeType]}


@router.get("/difficulty-levels")
async def get_difficulty_levels():
    return {"levels": [{"value": d.value, "label": d.value.title()} for d in DifficultyLevel]}
