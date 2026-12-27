"""
AR Learning DNA Visualization Service
Generates Three.js/WebXR scenes for AR viewing of Learning DNA profiles
"""

import json
import logging
import uuid
import math
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from db import supabase

logger = logging.getLogger(__name__)

DATA_DIR = Path("data/ar_dna")
DATA_DIR.mkdir(parents=True, exist_ok=True)

SCENES_DIR = DATA_DIR / "scenes"
SCENES_DIR.mkdir(parents=True, exist_ok=True)


ARCHETYPE_VISUALS = {
    "Innovator": {"color": "#8b5cf6", "secondary_color": "#a855f7", "particle_color": "#c084fc", "geometry": "torus_knot", "animation": "rotate_pulse", "description": "Creative, forward-thinking, explores new ideas"},
    "Analytical Explorer": {"color": "#3b82f6", "secondary_color": "#60a5fa", "particle_color": "#93c5fd", "geometry": "octahedron", "animation": "rotate_slow", "description": "Logical, data-driven, systematic thinker"},
    "Creative Builder": {"color": "#f59e0b", "secondary_color": "#fbbf24", "particle_color": "#fde68a", "geometry": "box", "animation": "assemble", "description": "Hands-on, practical, builds tangible solutions"},
    "Strategic Thinker": {"color": "#ef4444", "secondary_color": "#f87171", "particle_color": "#fecaca", "geometry": "pyramid", "animation": "pulse_glow", "description": "Plans ahead, sees patterns, strategic mindset"},
    "Systems Solver": {"color": "#10b981", "secondary_color": "#34d399", "particle_color": "#a7f3d0", "geometry": "sphere", "animation": "orbit_particles", "description": "Holistic thinker, connects complex systems"},
    "balanced-adaptive": {"color": "#6366f1", "secondary_color": "#818cf8", "particle_color": "#c7d2fe", "geometry": "icosahedron", "animation": "morph", "description": "Versatile learner, adapts to any situation"},
    "analytical-structured": {"color": "#0ea5e9", "secondary_color": "#38bdf8", "particle_color": "#bae6fd", "geometry": "cylinder", "animation": "stack", "description": "Organized, methodical, structured approach"},
    "expressive-collaborative": {"color": "#ec4899", "secondary_color": "#f472b6", "particle_color": "#fbcfe8", "geometry": "torus", "animation": "flow", "description": "Communicative, team-oriented, expressive"},
    "applied-practical": {"color": "#84cc16", "secondary_color": "#a3e635", "particle_color": "#d9f99d", "geometry": "cone", "animation": "grow", "description": "Practical, results-oriented, applies knowledge"}
}

DIMENSION_CONFIGS = {
    "logical_reasoning": {"label": "Logical\nReasoning", "color": "#3b82f6", "icon": "🧠"},
    "creativity": {"label": "Creativity", "color": "#f59e0b", "icon": "🎨"},
    "analytical_thinking": {"label": "Analytical\nThinking", "color": "#8b5cf6", "icon": "🔍"},
    "communication": {"label": "Communication", "color": "#ec4899", "icon": "💬"},
    "problem_solving": {"label": "Problem\nSolving", "color": "#10b981", "icon": "🛠️"}
}


@dataclass
class ARScene:
    id: str
    student_id: int
    student_name: str
    archetype: str
    scores: Dict[str, int]
    strengths: List[str]
    growth_areas: List[str]
    confidence_score: float
    scene_data: Dict[str, Any]
    qr_code_data: str
    created_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None


class ARDNAService:
    def __init__(self):
        self.base_url = "https://your-domain.com"

    def generate_ar_scene(
        self,
        student_id: int,
        student_name: str,
        learning_profile: Dict[str, Any],
        scores: Dict[str, int],
        base_url: str = ""
    ) -> ARScene:
        archetype = learning_profile.get("learning_archetype", "balanced-adaptive")
        strengths = learning_profile.get("strengths", [])
        growth_areas = learning_profile.get("growth_areas", [])
        confidence = learning_profile.get("confidence_score", 0.7)

        scene_data = self._build_scene_config(archetype, scores, strengths, growth_areas, confidence)
        scene_id = str(uuid.uuid4())
        qr_url = f"{base_url or self.base_url}/ar/view/{scene_id}"

        scene = ARScene(
            id=scene_id, student_id=student_id, student_name=student_name,
            archetype=archetype, scores=scores, strengths=strengths,
            growth_areas=growth_areas, confidence_score=confidence,
            scene_data=scene_data, qr_code_data=qr_url
        )

        self._save_scene(scene)
        return scene

    def _build_scene_config(self, archetype: str, scores: Dict[str, int], strengths: List[str], growth_areas: List[str], confidence: float) -> Dict[str, Any]:
        visual = ARCHETYPE_VISUALS.get(archetype, ARCHETYPE_VISUALS["balanced-adaptive"])
        normalized_scores = {k: v / 100.0 for k, v in scores.items()}

        dna_strands = self._create_dna_strands(normalized_scores, visual)
        central_geometry = self._create_central_geometry(visual, confidence)
        particles = self._create_particle_system(visual, normalized_scores)
        score_rings = self._create_score_rings(normalized_scores, visual)
        animations = self._create_animations(visual, normalized_scores)

        return {
            "version": "1.0", "archetype": archetype, "visual_theme": visual,
            "scene": {
                "background": {"color": "#0a0a0f", "opacity": 1.0},
                "camera": {"position": [0, 0, 5], "fov": 60},
                "lights": [
                    {"type": "ambient", "color": "#ffffff", "intensity": 0.4},
                    {"type": "directional", "color": visual["color"], "intensity": 0.8, "position": [5, 10, 5]},
                    {"type": "point", "color": visual["secondary_color"], "intensity": 0.6, "position": [-3, 5, 3]}
                ]
            },
            "objects": {
                "dna_strands": dna_strands, "central_geometry": central_geometry,
                "particles": particles, "score_rings": score_rings,
                "labels": self._create_labels(archetype, scores, strengths, growth_areas)
            },
            "animations": animations,
            "interactions": {
                "tap_strand": "show_dimension_detail", "tap_central": "show_archetype_info",
                "tap_ring": "show_score_detail", "pinch": "scale_scene", "drag": "rotate_scene"
            },
            "metadata": {"generated_at": datetime.utcnow().isoformat(), "student_name": "", "confidence": confidence}
        }

    def _create_dna_strands(self, scores: Dict[str, float], visual: Dict) -> List[Dict]:
        strands = []
        dimensions = list(DIMENSION_CONFIGS.keys())
        num_pairs = len(dimensions)

        for strand_idx in range(2):
            strand = {"id": f"dna_strand_{strand_idx}", "type": "dna_strand",
                      "color": visual["color"] if strand_idx == 0 else visual["secondary_color"],
                      "opacity": 0.8, "segments": [], "base_pairs": []}

            for i, dim in enumerate(dimensions):
                score = scores.get(dim, 0.5)
                height = (i - num_pairs / 2) * 0.8
                angle = (i / num_pairs) * 2 * math.pi * 2

                radius = 0.6
                x1 = radius * math.cos(angle); z1 = radius * math.sin(angle)
                x2 = -radius * math.cos(angle); z2 = -radius * math.sin(angle)

                base_pair = {"dimension": dim, "score": score, "height": height, "angle": angle,
                             "color": DIMENSION_CONFIGS[dim]["color"], "scale": 0.5 + score * 0.5,
                             "label": DIMENSION_CONFIGS[dim]["label"]}
                strand["base_pairs"].append(base_pair)

                strand["segments"].append({
                    "strand_1": {"x": x1, "y": height, "z": z1},
                    "strand_2": {"x": x2, "y": height, "z": z2}
                })

            strands.append(strand)
        return strands

    def _create_central_geometry(self, visual: Dict, confidence: float) -> Dict:
        geo_type = visual["geometry"]
        scale = 0.5 + confidence * 0.5

        geometry_configs = {
            "torus_knot": {"primitive": "torusKnot", "params": {"radius": 0.5, "tube": 0.15, "tubularSegments": 64, "radialSegments": 16}},
            "octahedron": {"primitive": "octahedron", "params": {"radius": 0.7, "detail": 1}},
            "box": {"primitive": "box", "params": {"width": 0.8, "height": 0.8, "depth": 0.8}},
            "pyramid": {"primitive": "cone", "params": {"radius": 0.6, "height": 1.0, "radialSegments": 4}},
            "sphere": {"primitive": "sphere", "params": {"radius": 0.6, "widthSegments": 32, "heightSegments": 32}},
            "icosahedron": {"primitive": "icosahedron", "params": {"radius": 0.6, "detail": 1}},
            "cylinder": {"primitive": "cylinder", "params": {"radiusTop": 0.4, "radiusBottom": 0.4, "height": 1.0, "radialSegments": 8}},
            "torus": {"primitive": "torus", "params": {"radius": 0.6, "tube": 0.2, "radialSegments": 16, "tubularSegments": 32}},
            "cone": {"primitive": "cone", "params": {"radius": 0.5, "height": 1.0, "radialSegments": 6}}
        }

        geo = geometry_configs.get(geo_type, geometry_configs["icosahedron"])

        return {"id": "central_geometry", "type": "central", "geometry": geo,
                "material": {"type": "meshPhysicalMaterial", "color": visual["color"],
                             "metalness": 0.3, "roughness": 0.2, "clearcoat": 0.5,
                             "clearcoatRoughness": 0.1, "emissive": visual["color"],
                             "emissiveIntensity": 0.2 * confidence},
                "scale": [scale, scale, scale], "position": [0, 0, 0],
                "animation": visual["animation"]}

    def _create_particle_system(self, visual: Dict, scores: Dict[str, float]) -> Dict:
        avg_score = sum(scores.values()) / len(scores) if scores else 0.5
        particle_count = int(100 + avg_score * 200)
        return {"id": "particle_system", "type": "particles", "count": particle_count,
                "color": visual["particle_color"], "size": 0.02, "spread": 3.0,
                "animation": "float", "speed": 0.5 + avg_score}

    def _create_score_rings(self, scores: Dict[str, float], visual: Dict) -> List[Dict]:
        rings = []
        dimensions = list(DIMENSION_CONFIGS.keys())
        for i, dim in enumerate(dimensions):
            score = scores.get(dim, 0.5)
            rings.append({"id": f"score_ring_{dim}", "dimension": dim, "score": score,
                          "radius": 1.5 + i * 0.3, "thickness": 0.08,
                          "color": DIMENSION_CONFIGS[dim]["color"], "fill_ratio": score,
                          "position": [0, (i - 2) * 0.5, 0], "rotation": [0, 0, 0],
                          "label": DIMENSION_CONFIGS[dim]["label"], "icon": DIMENSION_CONFIGS[dim]["icon"]})
        return rings

    def _create_labels(self, archetype: str, scores: Dict[str, int], strengths: List[str], growth_areas: List[str]) -> List[Dict]:
        labels = [{"id": "label_archetype", "text": f"{archetype}", "position": [0, -2.5, 0],
                   "font_size": 0.15, "color": "#ffffff", "anchor": "center"}]
        for i, strength in enumerate(strengths[:3]):
            labels.append({"id": f"label_strength_{i}", "text": f"✨ {strength}",
                           "position": [-2.5, 1.5 - i * 0.4, 0], "font_size": 0.08,
                           "color": "#10b981", "anchor": "left"})
        for i, growth in enumerate(growth_areas[:2]):
            labels.append({"id": f"label_growth_{i}", "text": f"📈 {growth}",
                           "position": [2.5, 1.5 - i * 0.4, 0], "font_size": 0.08,
                           "color": "#f59e0b", "anchor": "right"})
        return labels

    def _create_animations(self, visual: Dict, scores: Dict[str, float]) -> List[Dict]:
        animations = []
        anim_type = visual["animation"]

        central_anim = {"target": "central_geometry"}
        if anim_type == "rotate_pulse":
            central_anim.update({"type": "rotation_pulse", "axis": "y", "speed": 0.3, "pulse_scale": 1.1, "pulse_duration": 2.0})
        elif anim_type == "rotate_slow":
            central_anim.update({"type": "rotation", "axis": "y", "speed": 0.1})
        elif anim_type == "assemble":
            central_anim.update({"type": "morph", "from": "scattered", "to": "assembled", "duration": 3.0})
        elif anim_type == "pulse_glow":
            central_anim.update({"type": "emissive_pulse", "min_intensity": 0.1, "max_intensity": 0.5, "duration": 1.5})
        elif anim_type == "orbit_particles":
            central_anim.update({"type": "orbit", "radius": 1.0, "speed": 0.2, "particles": True})
        elif anim_type == "morph":
            central_anim.update({"type": "geometry_morph", "shapes": ["icosahedron", "sphere", "octahedron"], "duration": 4.0})
        elif anim_type == "flow":
            central_anim.update({"type": "flow", "direction": "horizontal", "speed": 0.5})
        elif anim_type == "grow":
            central_anim.update({"type": "scale_pulse", "min_scale": 0.9, "max_scale": 1.1, "duration": 2.0})
        elif anim_type == "stack":
            central_anim.update({"type": "stack_layers", "layer_count": 5, "duration": 2.5})
        animations.append(central_anim)

        animations.append({"target": "dna_strands", "type": "helix_rotate", "speed": 0.15, "direction": "alternating"})

        for i in range(5):
            animations.append({"target": f"score_ring_{list(DIMENSION_CONFIGS.keys())[i]}", "type": "ring_fill", "delay": i * 0.2, "duration": 1.0})

        animations.append({"target": "particle_system", "type": "float", "amplitude": 0.1, "speed": 0.5})
        return animations

    def _save_scene(self, scene: ARScene):
        try:
            # Save locally first (always works)
            scene_file = SCENES_DIR / f"{scene.id}.json"
            with open(scene_file, 'w') as f:
                json.dump(asdict(scene), f, indent=2, default=str)

            # Then try Supabase (may fail if table doesn't exist or no permissions)
            payload = {"id": scene.id, "student_id": scene.student_id, "student_name": scene.student_name,
                       "archetype": scene.archetype, "scores": scene.scores, "strengths": scene.strengths,
                       "growth_areas": scene.growth_areas, "confidence_score": scene.confidence_score,
                       "scene_data": scene.scene_data, "qr_code_data": scene.qr_code_data,
                       "created_at": scene.created_at.isoformat(),
                       "expires_at": scene.expires_at.isoformat() if scene.expires_at else None}
            supabase.table("ar_dna_scenes").upsert(payload).execute()

            logger.info(f"Saved AR scene {scene.id} for student {scene.student_id}")
        except Exception as e:
            logger.warning(f"AR scene saved locally, Supabase sync failed: {e}")

    def get_scene(self, scene_id: str) -> Optional[ARScene]:
        # Try local file first
        scene_file = SCENES_DIR / f"{scene_id}.json"
        if scene_file.exists():
            try:
                with open(scene_file, 'r') as f:
                    data = json.load(f)
                return ARScene(
                    id=data["id"], student_id=data["student_id"], student_name=data["student_name"],
                    archetype=data["archetype"], scores=data["scores"], strengths=data["strengths"],
                    growth_areas=data["growth_areas"], confidence_score=data["confidence_score"],
                    scene_data=data["scene_data"], qr_code_data=data["qr_code_data"],
                    created_at=datetime.fromisoformat(data["created_at"]),
                    expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None
                )
            except Exception as e:
                logger.error(f"Error reading local AR scene: {e}")

        # Fallback to Supabase
        try:
            response = supabase.table("ar_dna_scenes").select("*").eq("id", scene_id).execute()
            if response.data:
                row = response.data[0]
                return ARScene(id=row["id"], student_id=row["student_id"], student_name=row["student_name"],
                               archetype=row["archetype"], scores=row["scores"], strengths=row["strengths"],
                               growth_areas=row["growth_areas"], confidence_score=row["confidence_score"],
                               scene_data=row["scene_data"], qr_code_data=row["qr_code_data"],
                               created_at=datetime.fromisoformat(row["created_at"]),
                               expires_at=datetime.fromisoformat(row["expires_at"]) if row.get("expires_at") else None)
        except Exception as e:
            logger.error(f"Error fetching AR scene from Supabase: {e}")
        return None

    def get_student_scenes(self, student_id: int) -> List[ARScene]:
        scenes = []
        # Try local files first
        try:
            for scene_file in SCENES_DIR.glob("*.json"):
                try:
                    with open(scene_file, 'r') as f:
                        data = json.load(f)
                    if data.get("student_id") == student_id:
                        scenes.append(ARScene(
                            id=data["id"], student_id=data["student_id"], student_name=data["student_name"],
                            archetype=data["archetype"], scores=data["scores"], strengths=data["strengths"],
                            growth_areas=data["growth_areas"], confidence_score=data["confidence_score"],
                            scene_data=data["scene_data"], qr_code_data=data["qr_code_data"],
                            created_at=datetime.fromisoformat(data["created_at"]),
                            expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None
                        ))
                except Exception as e:
                    logger.error(f"Error reading local AR scene {scene_file}: {e}")
        except Exception as e:
            logger.error(f"Error scanning local AR scenes: {e}")

        # If no local scenes, try Supabase
        if not scenes:
            try:
                response = supabase.table("ar_dna_scenes").select("*").eq("student_id", student_id).order("created_at", desc=True).execute()
                for row in (response.data or []):
                    scenes.append(ARScene(id=row["id"], student_id=row["student_id"], student_name=row["student_name"],
                                          archetype=row["archetype"], scores=row["scores"], strengths=row["strengths"],
                                          growth_areas=row["growth_areas"], confidence_score=row["confidence_score"],
                                          scene_data=row["scene_data"], qr_code_data=row["qr_code_data"],
                                          created_at=datetime.fromisoformat(row["created_at"]),
                                          expires_at=datetime.fromisoformat(row["expires_at"]) if row.get("expires_at") else None))
            except Exception as e:
                logger.error(f"Error fetching student AR scenes from Supabase: {e}")

        # Sort by created_at descending
        scenes.sort(key=lambda s: s.created_at, reverse=True)
        return scenes


ar_dna_service = ARDNAService()
