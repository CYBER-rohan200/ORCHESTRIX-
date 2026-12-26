"""
Adaptive Learning Path Generator
Uses knowledge graphs and A* search to create personalized learning paths
"""

import heapq
import json
import logging
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from db import supabase
from app.agents.learning_dna_agent import generate_learning_dna_profile
from app.services.gamification.service import gamification_service

logger = logging.getLogger(__name__)

DATA_DIR = Path("data/learning_paths")
DATA_DIR.mkdir(parents=True, exist_ok=True)

CURRICULUM_GRAPH_PATH = DATA_DIR / "curriculum_graph.json"


class NodeType(str, Enum):
    CONCEPT = "concept"
    SKILL = "skill"
    TOPIC = "topic"
    UNIT = "unit"
    PROJECT = "project"
    ASSESSMENT = "assessment"


class DifficultyLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


@dataclass
class LearningNode:
    id: str
    title: str
    description: str
    node_type: NodeType
    subject: str
    grade_level: int
    difficulty: DifficultyLevel
    prerequisites: List[str] = field(default_factory=list)
    learning_objectives: List[str] = field(default_factory=list)
    estimated_hours: float = 1.0
    resources: List[Dict[str, Any]] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    xp_reward: int = 50
    g_score: float = 0
    h_score: float = 0
    f_score: float = 0

    def __lt__(self, other):
        return self.f_score < other.f_score


@dataclass
class LearningEdge:
    from_node: str
    to_node: str
    weight: float = 1.0
    relationship: str = "prerequisite"


@dataclass
class LearningPath:
    id: str
    student_id: int
    goal: str
    goal_node_id: str
    nodes: List[LearningNode]
    total_estimated_hours: float
    weekly_plan: List[Dict[str, Any]]
    milestones: List[Dict[str, Any]]
    created_at: datetime = field(default_factory=datetime.utcnow)
    status: str = "active"
    progress: float = 0.0
    current_node_index: int = 0
    adapted_for_archetype: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class KnowledgeGraph:
    def __init__(self):
        self.nodes: Dict[str, LearningNode] = {}
        self.edges: Dict[str, List[LearningEdge]] = {}
        self.reverse_edges: Dict[str, List[LearningEdge]] = {}
        self._load_or_create_graph()

    def _load_or_create_graph(self):
        if CURRICULUM_GRAPH_PATH.exists():
            try:
                with open(CURRICULUM_GRAPH_PATH) as f:
                    data = json.load(f)
                self._deserialize(data)
                logger.info(f"Loaded knowledge graph with {len(self.nodes)} nodes")
                return
            except Exception as e:
                logger.warning(f"Failed to load graph: {e}")
        self._create_default_graph()
        self.save()

    def _create_default_graph(self):
        math_nodes = [
            LearningNode("math_fractions_basic", "Understanding Fractions", "Basic fraction concepts",
                         NodeType.CONCEPT, "Mathematics", 6, DifficultyLevel.BEGINNER,
                         learning_objectives=["Identify numerator/denominator", "Represent fractions visually"],
                         estimated_hours=2, xp_reward=50, tags=["fractions", "basics"]),
            LearningNode("math_fractions_operations", "Fraction Operations", "Add, subtract, multiply, divide fractions",
                         NodeType.SKILL, "Mathematics", 6, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["math_fractions_basic"],
                         learning_objectives=["Add/subtract like fractions", "Multiply fractions", "Divide fractions"],
                         estimated_hours=4, xp_reward=100, tags=["fractions", "operations"]),
            LearningNode("math_decimals", "Decimal Numbers", "Understanding and operating with decimals",
                         NodeType.CONCEPT, "Mathematics", 6, DifficultyLevel.BEGINNER,
                         learning_objectives=["Place value", "Convert fractions to decimals", "Decimal operations"],
                         estimated_hours=3, xp_reward=75, tags=["decimals", "basics"]),
            LearningNode("math_percentages", "Percentages", "Understanding and calculating percentages",
                         NodeType.SKILL, "Mathematics", 7, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["math_fractions_operations", "math_decimals"],
                         learning_objectives=["Convert between fractions/decimals/percentages", "Calculate percentages", "Percentage word problems"],
                         estimated_hours=3, xp_reward=100, tags=["percentages", "applications"]),
            LearningNode("math_algebra_intro", "Introduction to Algebra", "Variables, expressions, basic equations",
                         NodeType.TOPIC, "Mathematics", 7, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["math_fractions_operations"],
                         learning_objectives=["Understand variables", "Write algebraic expressions", "Solve one-step equations"],
                         estimated_hours=5, xp_reward=150, tags=["algebra", "variables"]),
            LearningNode("math_linear_equations", "Linear Equations", "Solving and graphing linear equations",
                         NodeType.SKILL, "Mathematics", 8, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["math_algebra_intro"],
                         learning_objectives=["Solve two-step equations", "Graph linear equations", "Slope-intercept form"],
                         estimated_hours=6, xp_reward=200, tags=["algebra", "graphing"]),
            LearningNode("math_geometry_basic", "Basic Geometry", "Shapes, angles, area, perimeter",
                         NodeType.TOPIC, "Mathematics", 6, DifficultyLevel.BEGINNER,
                         learning_objectives=["Identify shapes", "Calculate area/perimeter", "Angle relationships"],
                         estimated_hours=4, xp_reward=100, tags=["geometry", "shapes"]),
            LearningNode("math_pythagorean", "Pythagorean Theorem", "Right triangles and distance formula",
                         NodeType.SKILL, "Mathematics", 8, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["math_geometry_basic", "math_algebra_intro"],
                         learning_objectives=["Apply Pythagorean theorem", "Distance formula", "Real-world applications"],
                         estimated_hours=3, xp_reward=150, tags=["geometry", "theorems"]),
            LearningNode("math_statistics", "Statistics & Probability", "Data analysis, mean/median/mode, basic probability",
                         NodeType.TOPIC, "Mathematics", 7, DifficultyLevel.BEGINNER,
                         learning_objectives=["Calculate measures of center", "Create graphs", "Basic probability"],
                         estimated_hours=4, xp_reward=100, tags=["statistics", "data"]),
            LearningNode("math_quadratics", "Quadratic Equations", "Factoring, quadratic formula, parabolas",
                         NodeType.SKILL, "Mathematics", 9, DifficultyLevel.ADVANCED,
                         prerequisites=["math_linear_equations"],
                         learning_objectives=["Factor quadratics", "Quadratic formula", "Graph parabolas", "Vertex form"],
                         estimated_hours=6, xp_reward=250, tags=["algebra", "quadratics"]),
        ]

        science_nodes = [
            LearningNode("sci_scientific_method", "Scientific Method", "Observation, hypothesis, experiment, conclusion",
                         NodeType.CONCEPT, "Science", 6, DifficultyLevel.BEGINNER,
                         learning_objectives=["Steps of scientific method", "Design simple experiments", "Record observations"],
                         estimated_hours=2, xp_reward=50, tags=["method", "inquiry"]),
            LearningNode("sci_matter_states", "States of Matter", "Solid, liquid, gas, phase changes",
                         NodeType.CONCEPT, "Science", 6, DifficultyLevel.BEGINNER,
                         learning_objectives=["Identify states", "Phase changes", "Particle model"],
                         estimated_hours=3, xp_reward=75, tags=["chemistry", "matter"]),
            LearningNode("sci_atoms_elements", "Atoms & Elements", "Atomic structure, periodic table basics",
                         NodeType.TOPIC, "Science", 7, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["sci_matter_states"],
                         learning_objectives=["Protons/neutrons/electrons", "Periodic table organization", "Chemical symbols"],
                         estimated_hours=4, xp_reward=100, tags=["chemistry", "atoms"]),
            LearningNode("sci_chemical_reactions", "Chemical Reactions", "Reactants, products, balancing equations",
                         NodeType.SKILL, "Science", 8, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["sci_atoms_elements"],
                         learning_objectives=["Identify reaction types", "Balance equations", "Conservation of mass"],
                         estimated_hours=5, xp_reward=150, tags=["chemistry", "reactions"]),
            LearningNode("sci_forces_motion", "Forces & Motion", "Newton's laws, friction, gravity",
                         NodeType.TOPIC, "Science", 7, DifficultyLevel.BEGINNER,
                         learning_objectives=["Identify forces", "Newton's three laws", "Calculate net force"],
                         estimated_hours=4, xp_reward=100, tags=["physics", "mechanics"]),
            LearningNode("sci_energy", "Energy Forms & Transfer", "Kinetic, potential, conservation of energy",
                         NodeType.TOPIC, "Science", 8, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["sci_forces_motion"],
                         learning_objectives=["Energy types", "Energy transformations", "Conservation of energy"],
                         estimated_hours=4, xp_reward=125, tags=["physics", "energy"]),
            LearningNode("sci_cells", "Cell Biology", "Cell structure, organelles, cell theory",
                         NodeType.CONCEPT, "Science", 7, DifficultyLevel.BEGINNER,
                         learning_objectives=["Cell parts and functions", "Plant vs animal cells", "Microscope use"],
                         estimated_hours=3, xp_reward=75, tags=["biology", "cells"]),
            LearningNode("sci_genetics", "Genetics & Heredity", "DNA, genes, inheritance patterns",
                         NodeType.TOPIC, "Science", 8, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["sci_cells"],
                         learning_objectives=["DNA structure", "Dominant/recessive traits", "Punnett squares"],
                         estimated_hours=5, xp_reward=150, tags=["biology", "genetics"]),
            LearningNode("sci_ecosystems", "Ecosystems & Ecology", "Food webs, energy flow, biodiversity",
                         NodeType.TOPIC, "Science", 7, DifficultyLevel.INTERMEDIATE,
                         prerequisites=["sci_cells"],
                         learning_objectives=["Ecosystem components", "Food chains/webs", "Human impact"],
                         estimated_hours=4, xp_reward=100, tags=["biology", "ecology"]),
        ]

        all_nodes = math_nodes + science_nodes
        for node in all_nodes:
            self.add_node(node)

        for node in all_nodes:
            for prereq_id in node.prerequisites:
                self.add_edge(prereq_id, node.id, weight=1.0, relationship="prerequisite")

    def add_node(self, node: LearningNode):
        self.nodes[node.id] = node
        if node.id not in self.edges:
            self.edges[node.id] = []
        if node.id not in self.reverse_edges:
            self.reverse_edges[node.id] = []

    def add_edge(self, from_id: str, to_id: str, weight: float = 1.0, relationship: str = "prerequisite"):
        if from_id not in self.nodes or to_id not in self.nodes:
            return
        edge = LearningEdge(from_id, to_id, weight, relationship)
        self.edges[from_id].append(edge)
        self.reverse_edges[to_id].append(edge)

    def get_node(self, node_id: str) -> Optional[LearningNode]:
        return self.nodes.get(node_id)

    def get_prerequisites(self, node_id: str) -> List[LearningNode]:
        return [self.nodes[e.from_node] for e in self.reverse_edges.get(node_id, []) if e.from_node in self.nodes]

    def get_next_nodes(self, node_id: str) -> List[LearningNode]:
        return [self.nodes[e.to_node] for e in self.edges.get(node_id, []) if e.to_node in self.nodes]

    def get_all_nodes(self) -> List[LearningNode]:
        return list(self.nodes.values())

    def save(self):
        data = {
            "nodes": {nid: asdict(node) for nid, node in self.nodes.items()},
            "edges": {fid: [asdict(e) for e in edges] for fid, edges in self.edges.items()}
        }
        with open(CURRICULUM_GRAPH_PATH, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    def _deserialize(self, data: Dict):
        for nid, ndata in data.get("nodes", {}).items():
            ndata["node_type"] = NodeType(ndata["node_type"])
            ndata["difficulty"] = DifficultyLevel(ndata["difficulty"])
            self.nodes[nid] = LearningNode(**ndata)

        for fid, edges_data in data.get("edges", {}).items():
            self.edges[fid] = [LearningEdge(**e) for e in edges_data]
            for e in self.edges[fid]:
                if e.to_node not in self.reverse_edges:
                    self.reverse_edges[e.to_node] = []
                self.reverse_edges[e.to_node].append(e)


class AdaptivePathGenerator:
    def __init__(self):
        self.graph = KnowledgeGraph()
        self.archetype_preferences = {
            "Innovator": {"prefers": [NodeType.PROJECT, NodeType.CONCEPT], "avoids": [], "pace": 1.2},
            "Analytical Explorer": {"prefers": [NodeType.CONCEPT, NodeType.SKILL], "avoids": [], "pace": 1.0},
            "Creative Builder": {"prefers": [NodeType.PROJECT, NodeType.SKILL], "avoids": [NodeType.ASSESSMENT], "pace": 1.1},
            "Strategic Thinker": {"prefers": [NodeType.TOPIC, NodeType.CONCEPT], "avoids": [], "pace": 0.9},
            "Systems Solver": {"prefers": [NodeType.CONCEPT, NodeType.SKILL], "avoids": [], "pace": 1.0},
            "balanced-adaptive": {"prefers": [NodeType.CONCEPT, NodeType.SKILL, NodeType.PROJECT], "avoids": [], "pace": 1.0},
            "analytical-structured": {"prefers": [NodeType.CONCEPT, NodeType.SKILL], "avoids": [NodeType.PROJECT], "pace": 0.9},
            "expressive-collaborative": {"prefers": [NodeType.PROJECT, NodeType.TOPIC], "avoids": [], "pace": 1.1},
            "applied-practical": {"prefers": [NodeType.SKILL, NodeType.PROJECT], "avoids": [NodeType.CONCEPT], "pace": 1.2},
        }

    def _heuristic(self, node: LearningNode, goal_node: LearningNode) -> float:
        difficulty_order = {"beginner": 1, "intermediate": 2, "advanced": 3, "expert": 4}
        diff_diff = abs(difficulty_order.get(node.difficulty.value, 2) - difficulty_order.get(goal_node.difficulty.value, 2))
        subject_bonus = 0 if node.subject == goal_node.subject else 2
        return diff_diff * 1.5 + subject_bonus

    def _get_node_cost(self, node: LearningNode, profile: Dict[str, Any]) -> float:
        base_cost = node.estimated_hours
        archetype = profile.get("learning_archetype", "balanced-adaptive")
        prefs = self.archetype_preferences.get(archetype, self.archetype_preferences["balanced-adaptive"])

        if node.node_type in prefs["prefers"]:
            base_cost *= 0.8
        if node.node_type in prefs["avoids"]:
            base_cost *= 1.5

        student_level = profile.get("grade_level", 8)
        if node.grade_level > student_level + 1:
            base_cost *= 1.5
        elif node.grade_level < student_level - 1:
            base_cost *= 0.7

        strengths = profile.get("strengths", [])
        node_tags = set(node.tags)
        strength_overlap = len([s for s in strengths if any(tag in s.lower() for tag in node_tags)])
        if strength_overlap > 0:
            base_cost *= 0.8

        growth_areas = profile.get("growth_areas", [])
        growth_overlap = len([g for g in growth_areas if any(tag in g.lower() for tag in node_tags)])
        if growth_overlap > 0:
            base_cost *= 1.3

        return base_cost * prefs["pace"]

    def find_path(
        self,
        student_id: int,
        start_node_ids: List[str],
        goal_node_id: str,
        max_hours_per_week: float = 5.0,
        weeks: int = 8
    ) -> Optional[LearningPath]:
        profile = self._get_student_profile(student_id)
        if not profile:
            return None

        goal_node = self.graph.get_node(goal_node_id)
        if not goal_node:
            return None

        open_set = []
        came_from = {}
        g_scores = {}
        f_scores = {}

        for start_id in start_node_ids:
            start_node = self.graph.get_node(start_id)
            if not start_node:
                continue
            g_scores[start_id] = 0
            h = self._heuristic(start_node, goal_node)
            f_scores[start_id] = h
            start_node.g_score = 0
            start_node.h_score = h
            start_node.f_score = h
            heapq.heappush(open_set, start_node)

        visited = set()
        best_goal_node = None

        while open_set:
            current = heapq.heappop(open_set)
            current_id = current.id

            if current_id in visited:
                continue
            visited.add(current_id)

            if current_id == goal_node_id:
                best_goal_node = current
                break

            for edge in self.graph.edges.get(current_id, []):
                neighbor_id = edge.to_node
                if neighbor_id in visited:
                    continue

                neighbor = self.graph.get_node(neighbor_id)
                if not neighbor:
                    continue

                cost = self._get_node_cost(neighbor, profile) * edge.weight
                tentative_g = g_scores.get(current_id, float('inf')) + cost

                if tentative_g < g_scores.get(neighbor_id, float('inf')):
                    came_from[neighbor_id] = current_id
                    g_scores[neighbor_id] = tentative_g
                    h = self._heuristic(neighbor, goal_node)
                    f = tentative_g + h
                    f_scores[neighbor_id] = f
                    neighbor.g_score = tentative_g
                    neighbor.h_score = h
                    neighbor.f_score = f
                    heapq.heappush(open_set, neighbor)

        if not best_goal_node:
            logger.warning(f"No path found to {goal_node_id}")
            return None

        path_nodes = []
        node_id = goal_node_id
        while node_id in came_from or node_id in start_node_ids:
            node = self.graph.get_node(node_id)
            if node:
                path_nodes.append(node)
            node_id = came_from.get(node_id)
            if not node_id:
                break

        path_nodes.reverse()
        return self._create_learning_path(student_id, profile, path_nodes, goal_node_id, max_hours_per_week, weeks)

    def _get_student_profile(self, student_id: int) -> Optional[Dict[str, Any]]:
        try:
            response = supabase.table("learning_profiles").select("*").eq("student_id", student_id).order("created_at", desc=True).limit(1).execute()
            if response.data:
                return response.data[0]
        except Exception as e:
            logger.error(f"Error fetching student profile: {e}")
        try:
            gp = gamification_service.get_profile(student_id)
            return {"learning_archetype": gp.current_archetype, "grade_level": 8, "strengths": [], "growth_areas": []}
        except Exception:
            pass
        return None

    def _create_learning_path(
        self,
        student_id: int,
        profile: Dict[str, Any],
        nodes: List[LearningNode],
        goal_node_id: str,
        max_hours_per_week: float,
        weeks: int
    ) -> LearningPath:
        total_hours = sum(n.estimated_hours for n in nodes)
        max_total_hours = max_hours_per_week * weeks

        if total_hours > max_total_hours:
            essential = [n for n in nodes if n.node_type in [NodeType.CONCEPT, NodeType.SKILL] or n.id == goal_node_id]
            optional = [n for n in nodes if n not in essential]
            remaining_hours = max_total_hours - sum(n.estimated_hours for n in essential)
            optional_sorted = sorted(optional, key=lambda n: n.estimated_hours)
            for node in optional_sorted:
                if node.estimated_hours <= remaining_hours:
                    essential.append(node)
                    remaining_hours -= node.estimated_hours
            nodes = essential
            total_hours = sum(n.estimated_hours for n in nodes)

        weekly_plan = self._create_weekly_plan(nodes, max_hours_per_week, weeks)
        milestones = self._create_milestones(nodes, weekly_plan)

        path = LearningPath(
            id=str(uuid.uuid4()),
            student_id=student_id,
            goal=f"Master {self.graph.get_node(goal_node_id).title if self.graph.get_node(goal_node_id) else goal_node_id}",
            goal_node_id=goal_node_id,
            nodes=nodes,
            total_estimated_hours=total_hours,
            weekly_plan=weekly_plan,
            milestones=milestones,
            adapted_for_archetype=profile.get("learning_archetype", "unknown")
        )

        self._save_path(path)
        return path

    def _create_weekly_plan(self, nodes: List[LearningNode], max_hours_per_week: float, weeks: int) -> List[Dict[str, Any]]:
        weekly_plan = []
        current_week = 1
        current_week_hours = 0
        current_week_nodes = []
        week_start = datetime.utcnow()

        for node in nodes:
            if current_week_hours + node.estimated_hours > max_hours_per_week and current_week_nodes:
                weekly_plan.append({
                    "week_number": current_week,
                    "start_date": week_start.isoformat(),
                    "end_date": (week_start + timedelta(days=6)).isoformat(),
                    "nodes": [asdict(n) for n in current_week_nodes],
                    "total_hours": current_week_hours,
                    "objectives": self._extract_objectives(current_week_nodes),
                    "assessments": self._suggest_assessments(current_week_nodes),
                    "resources": self._collect_resources(current_week_nodes)
                })
                current_week += 1
                if current_week > weeks:
                    break
                week_start += timedelta(days=7)
                current_week_hours = 0
                current_week_nodes = []

            current_week_nodes.append(node)
            current_week_hours += node.estimated_hours

        if current_week_nodes and current_week <= weeks:
            weekly_plan.append({
                "week_number": current_week,
                "start_date": week_start.isoformat(),
                "end_date": (week_start + timedelta(days=6)).isoformat(),
                "nodes": [asdict(n) for n in current_week_nodes],
                "total_hours": current_week_hours,
                "objectives": self._extract_objectives(current_week_nodes),
                "assessments": self._suggest_assessments(current_week_nodes),
                "resources": self._collect_resources(current_week_nodes)
            })

        return weekly_plan

    def _create_milestones(self, nodes: List[LearningNode], weekly_plan: List[Dict]) -> List[Dict[str, Any]]:
        milestones = []
        concept_nodes = [n for n in nodes if n.node_type == NodeType.CONCEPT]
        skill_nodes = [n for n in nodes if n.node_type == NodeType.SKILL]

        for node in concept_nodes:
            week_num = next((w["week_number"] for w in weekly_plan if any(n["id"] == node.id for n in w["nodes"])), 0)
            if week_num:
                milestones.append({
                    "id": f"milestone_{node.id}",
                    "title": f"Mastered: {node.title}",
                    "description": f"Complete understanding of {node.title}",
                    "week": week_num,
                    "node_ids": [node.id],
                    "xp_reward": node.xp_reward,
                    "type": "concept_mastery"
                })

        for node in skill_nodes:
            week_num = next((w["week_number"] for w in weekly_plan if any(n["id"] == node.id for n in w["nodes"])), 0)
            if week_num:
                milestones.append({
                    "id": f"milestone_{node.id}",
                    "title": f"Skill Acquired: {node.title}",
                    "description": f"Demonstrated proficiency in {node.title}",
                    "week": week_num,
                    "node_ids": [node.id],
                    "xp_reward": node.xp_reward,
                    "type": "skill_mastery"
                })

        if nodes:
            final_node = nodes[-1]
            final_week = weekly_plan[-1]["week_number"] if weekly_plan else 1
            milestones.append({
                "id": "milestone_final",
                "title": "Learning Goal Achieved!",
                "description": f"Completed learning path: {final_node.title}",
                "week": final_week,
                "node_ids": [n.id for n in nodes],
                "xp_reward": 500,
                "type": "goal_completion"
            })

        return milestones

    def _extract_objectives(self, nodes: List[LearningNode]) -> List[str]:
        objectives = []
        for node in nodes:
            objectives.extend(node.learning_objectives)
        return list(set(objectives))[:5]

    def _suggest_assessments(self, nodes: List[LearningNode]) -> List[str]:
        assessments = []
        for node in nodes:
            if node.node_type == NodeType.SKILL:
                assessments.append(f"Practice exercises: {node.title}")
            elif node.node_type == NodeType.CONCEPT:
                assessments.append(f"Concept check: {node.title}")
        return assessments[:3]

    def _collect_resources(self, nodes: List[LearningNode]) -> List[Dict[str, Any]]:
        resources = []
        for node in nodes:
            resources.extend(node.resources)
        return resources[:10]

    def _save_path(self, path: LearningPath):
        try:
            payload = {
                "id": path.id, "student_id": path.student_id, "goal": path.goal,
                "goal_node_id": path.goal_node_id,
                "nodes": [asdict(n) for n in path.nodes],
                "total_estimated_hours": path.total_estimated_hours,
                "weekly_plan": path.weekly_plan, "milestones": path.milestones,
                "created_at": path.created_at.isoformat(), "status": path.status,
                "progress": path.progress, "current_node_index": path.current_node_index,
                "adapted_for_archetype": path.adapted_for_archetype, "metadata": path.metadata
            }
            supabase.table("learning_paths").upsert(payload).execute()
        except Exception as e:
            logger.error(f"Failed to save learning path: {e}")

    def get_student_paths(self, student_id: int) -> List[LearningPath]:
        try:
            response = supabase.table("learning_paths").select("*").eq("student_id", student_id).order("created_at", desc=True).execute()
            paths = []
            for row in (response.data or []):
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
                paths.append(path)
            return paths
        except Exception as e:
            logger.error(f"Error fetching learning paths: {e}")
            return []

    def update_progress(self, path_id: str, completed_node_id: str) -> Optional[LearningPath]:
        try:
            response = supabase.table("learning_paths").select("*").eq("id", path_id).execute()
            if not response.data:
                return None

            row = response.data[0]
            nodes = [LearningNode(**n) for n in row.get("nodes", [])]
            completed_idx = next((i for i, n in enumerate(nodes) if n.id == completed_node_id), -1)
            if completed_idx == -1:
                return None

            new_index = max(row.get("current_node_index", 0), completed_idx + 1)
            progress = new_index / len(nodes) if nodes else 0
            status = "completed" if progress >= 1.0 else "active"

            completed_node = nodes[completed_idx]
            gamification_service.add_xp(row["student_id"], completed_node.xp_reward, f"completed_{completed_node_id}")

            milestones = row.get("milestones", [])
            for milestone in milestones:
                if completed_node_id in milestone.get("node_ids", []) and not milestone.get("claimed", False):
                    gamification_service.add_xp(row["student_id"], milestone.get("xp_reward", 0), f"milestone_{milestone['id']}")
                    milestone["claimed"] = True

            supabase.table("learning_paths").update({
                "current_node_index": new_index, "progress": progress, "status": status,
                "milestones": milestones, "updated_at": datetime.utcnow().isoformat()
            }).eq("id", path_id).execute()

            return self.get_student_paths(row["student_id"])[0] if self.get_student_paths(row["student_id"]) else None

        except Exception as e:
            logger.error(f"Error updating progress: {e}")
            return None

    def recommend_next_steps(self, student_id: int) -> List[Dict[str, Any]]:
        paths = self.get_student_paths(student_id)
        active_paths = [p for p in paths if p.status == "active"]

        recommendations = []
        for path in active_paths:
            if path.current_node_index < len(path.nodes):
                next_node = path.nodes[path.current_node_index]
                recommendations.append({
                    "path_id": path.id, "path_goal": path.goal,
                    "next_node": asdict(next_node),
                    "week_info": path.weekly_plan[path.current_node_index // 3] if path.weekly_plan else None,
                    "estimated_hours": next_node.estimated_hours
                })
        return recommendations


adaptive_path_generator = AdaptivePathGenerator()
