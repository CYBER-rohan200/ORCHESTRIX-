import json
import logging
import re
from typing import Any

from app.agents.ai_agent import generate_ai_response

logger = logging.getLogger(__name__)

LEARNING_DNA_ARCHETYPES = [
    "Innovator",
    "Analytical Explorer",
    "Creative Builder",
    "Strategic Thinker",
    "Systems Solver",
]

DNA_SCHEMA_KEYS = [
    "learning_archetype",
    "strengths",
    "growth_areas",
    "subject_recommendations",
    "aptitude_narrative_summary",
    "confidence_score",
]


def build_learning_dna_prompt(discovery_payload: dict[str, Any]) -> str:
    return (
        "You are an education diagnostics model. Analyze discovery test responses and return ONLY valid JSON.\n"
        "Required schema:\n"
        "{\n"
        '  "learning_archetype": "<one of: Innovator | Analytical Explorer | Creative Builder | Strategic Thinker | Systems Solver>",\n'
        '  "strengths": ["string", "..."],\n'
        '  "growth_areas": ["string", "..."],\n'
        '  "subject_recommendations": ["string", "..."],\n'
        '  "aptitude_narrative_summary": "string",\n'
        '  "confidence_score": <float 0.0 to 1.0>\n'
        "}\n"
        "Rules:\n"
        "1) Return only JSON object with exact keys.\n"
        "2) strengths/growth_areas/subject_recommendations must be arrays with at least 2 concise items.\n"
        "3) confidence_score must reflect evidence quality from responses.\n"
        f"4) Archetype must be one of: {', '.join(LEARNING_DNA_ARCHETYPES)}.\n\n"
        f"Discovery input:\n{json.dumps(discovery_payload, ensure_ascii=True)}"
    )


def generate_learning_dna_profile(
    discovery_payload: dict[str, Any],
    force_fallback: bool = False,
) -> dict[str, Any]:
    if force_fallback:
        return _fallback_profile(discovery_payload, "Forced fallback for deterministic path.")

    prompt = build_learning_dna_prompt(discovery_payload)
    raw_output = generate_ai_response(prompt)
    parsed = _extract_json_object(raw_output)
    if not parsed:
        logger.warning("Learning DNA model output not parseable, using fallback.")
        return _fallback_profile(discovery_payload, "Model output not parseable.")

    normalized = _normalize_profile(parsed)
    if not _is_valid_profile(normalized):
        logger.warning("Learning DNA model output invalid schema, using fallback.")
        return _fallback_profile(discovery_payload, "Model output failed schema validation.")

    return normalized


def _extract_json_object(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    text = text.strip()
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        return None
    return None


def _normalize_profile(data: dict[str, Any]) -> dict[str, Any]:
    profile = {
        "learning_archetype": str(data.get("learning_archetype", "")).strip(),
        "strengths": _coerce_list(data.get("strengths")),
        "growth_areas": _coerce_list(data.get("growth_areas")),
        "subject_recommendations": _coerce_list(data.get("subject_recommendations")),
        "aptitude_narrative_summary": str(data.get("aptitude_narrative_summary", "")).strip(),
        "confidence_score": _coerce_confidence(data.get("confidence_score")),
    }
    return profile


def _coerce_list(value: Any) -> list[str]:
    if isinstance(value, list):
        cleaned = [str(item).strip() for item in value if str(item).strip()]
        return cleaned
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _coerce_confidence(value: Any) -> float:
    try:
        score = float(value)
    except Exception:
        return 0.0
    return max(0.0, min(1.0, score))


def _is_valid_profile(profile: dict[str, Any]) -> bool:
    for key in DNA_SCHEMA_KEYS:
        if key not in profile:
            return False
    if profile["learning_archetype"] not in LEARNING_DNA_ARCHETYPES:
        return False
    if len(profile["strengths"]) < 2 or len(profile["growth_areas"]) < 2 or len(profile["subject_recommendations"]) < 2:
        return False
    if not profile["aptitude_narrative_summary"]:
        return False
    if not (0.0 <= profile["confidence_score"] <= 1.0):
        return False
    return True


def _fallback_profile(discovery_payload: dict[str, Any], reason: str) -> dict[str, Any]:
    scores = _derive_dimension_scores(discovery_payload)
    archetype = _select_archetype(scores)
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    strengths = [_humanize_dimension(ranked[0][0]), _humanize_dimension(ranked[1][0])]
    growth = [_humanize_dimension(ranked[-1][0]), _humanize_dimension(ranked[-2][0])]
    subjects = _subject_recommendations_for_archetype(archetype)
    confidence = _confidence_from_scores(scores)
    summary = (
        f"Profile indicates {archetype} traits with strongest potential in {strengths[0]} and {strengths[1]}. "
        f"Focus improvement on {growth[0]} while sustaining strengths through project-based practice."
    )
    logger.info("Learning DNA fallback used", extra={"reason": reason, "archetype": archetype})
    return {
        "learning_archetype": archetype,
        "strengths": strengths,
        "growth_areas": growth,
        "subject_recommendations": subjects,
        "aptitude_narrative_summary": summary,
        "confidence_score": confidence,
    }


def _derive_dimension_scores(discovery_payload: dict[str, Any]) -> dict[str, int]:
    answers = discovery_payload.get("answers", [])
    baseline = {
        "logical_reasoning": 50,
        "creativity": 50,
        "analytical_thinking": 50,
        "communication": 50,
        "problem_solving": 50,
    }
    joined = " ".join(str(item.get("answer", "")).lower() for item in answers)
    if any(token in joined for token in ("logic", "number", "pattern", "analyze")):
        baseline["logical_reasoning"] += 25
        baseline["analytical_thinking"] += 15
    if any(token in joined for token in ("creative", "design", "art", "build")):
        baseline["creativity"] += 25
    if any(token in joined for token in ("team", "lead", "present", "explain")):
        baseline["communication"] += 20
    if any(token in joined for token in ("solve", "strategy", "plan", "system")):
        baseline["problem_solving"] += 20
        baseline["analytical_thinking"] += 10
    return {k: max(0, min(100, v)) for k, v in baseline.items()}


def _select_archetype(scores: dict[str, int]) -> str:
    top_two = [k for k, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:2]]
    top_set = set(top_two)
    if {"creativity", "communication"} <= top_set:
        return "Innovator"
    if {"logical_reasoning", "analytical_thinking"} <= top_set:
        return "Analytical Explorer"
    if {"creativity", "problem_solving"} <= top_set:
        return "Creative Builder"
    if {"analytical_thinking", "problem_solving"} <= top_set:
        return "Strategic Thinker"
    return "Systems Solver"


def _subject_recommendations_for_archetype(archetype: str) -> list[str]:
    mapping = {
        "Innovator": ["Design Thinking", "Communication Studies", "Entrepreneurship"],
        "Analytical Explorer": ["Mathematics", "Data Interpretation", "Science Research"],
        "Creative Builder": ["STEM Projects", "Product Design", "Computer Applications"],
        "Strategic Thinker": ["Economics", "Advanced Problem Solving", "Operations Basics"],
        "Systems Solver": ["Systems Science", "Computer Science", "Applied Mathematics"],
    }
    return mapping.get(archetype, ["Mathematics", "Science", "Communication"])


def _confidence_from_scores(scores: dict[str, int]) -> float:
    spread = max(scores.values()) - min(scores.values())
    score = 0.55 + (spread / 200)
    return round(max(0.5, min(0.95, score)), 2)


def _humanize_dimension(dimension: str) -> str:
    return dimension.replace("_", " ").title()
