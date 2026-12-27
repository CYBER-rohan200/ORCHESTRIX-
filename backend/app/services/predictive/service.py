"""
Predictive Analytics Service for Early Warning System
ML models for dropout risk, academic struggle prediction, and intervention recommendations
"""

from __future__ import annotations
import json
import logging
import pickle
import numpy as np
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from db import supabase
from app.core.websockets.manager import manager, EventType

logger = logging.getLogger(__name__)

MODEL_DIR = Path("models/predictive")
MODEL_DIR.mkdir(parents=True, exist_ok=True)


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class InterventionType(str, Enum):
    PARENT_MEETING = "parent_meeting"
    PEER_MENTOR = "peer_mentor"
    TUTORING = "tutoring"
    COUNSELING = "counseling"
    SCHEDULE_ADJUSTMENT = "schedule_adjustment"
    ENGAGEMENT_BOOST = "engagement_boost"
    STUDY_PLAN = "study_plan"
    ATTENDANCE_CONTRACT = "attendance_contract"


@dataclass
class StudentFeatures:
    """Feature vector for a student"""
    student_id: int
    attendance_rate_7d: float
    attendance_rate_30d: float
    attendance_trend: float
    consecutive_absences: int
    late_rate: float
    avg_marks_7d: float
    avg_marks_30d: float
    marks_trend: float
    submission_rate: float
    avg_submission_delay: float
    failed_assignments: int
    login_frequency_7d: float
    session_duration_avg: float
    resource_access_count: int
    forum_participation: int
    parent_response_rate: float
    risk_events_30d: int
    intervention_count_90d: int
    last_intervention_days: int
    grade_level: int
    learning_archetype: str
    months_enrolled: int

    def to_array(self) -> np.ndarray:
        archetype_map = {
            "Innovator": 0, "Analytical Explorer": 1,
            "Creative Builder": 2, "Strategic Thinker": 3,
            "Systems Solver": 4, "balanced-adaptive": 5,
            "analytical-structured": 6, "expressive-collaborative": 7,
            "applied-practical": 8
        }
        return np.array([
            self.attendance_rate_7d, self.attendance_rate_30d, self.attendance_trend,
            self.consecutive_absences, self.late_rate,
            self.avg_marks_7d, self.avg_marks_30d, self.marks_trend,
            self.submission_rate, self.avg_submission_delay, self.failed_assignments,
            self.login_frequency_7d, self.session_duration_avg, self.resource_access_count,
            self.forum_participation, self.parent_response_rate,
            self.risk_events_30d, self.intervention_count_90d, self.last_intervention_days,
            self.grade_level, archetype_map.get(self.learning_archetype, 5),
            self.months_enrolled
        ], dtype=np.float32)

    @classmethod
    def feature_names(cls) -> List[str]:
        return [
            "attendance_rate_7d", "attendance_rate_30d", "attendance_trend",
            "consecutive_absences", "late_rate",
            "avg_marks_7d", "avg_marks_30d", "marks_trend",
            "submission_rate", "avg_submission_delay", "failed_assignments",
            "login_frequency_7d", "session_duration_avg", "resource_access_count",
            "forum_participation", "parent_response_rate",
            "risk_events_30d", "intervention_count_90d", "last_intervention_days",
            "grade_level", "learning_archetype_encoded", "months_enrolled"
        ]


@dataclass
class PredictionResult:
    student_id: int
    risk_level: RiskLevel
    dropout_probability: float
    struggle_probability: float
    key_risk_factors: List[str]
    recommended_interventions: List[InterventionType]
    confidence: float
    prediction_horizon_days: int = 14
    generated_at: datetime = None

    def __post_init__(self):
        if self.generated_at is None:
            self.generated_at = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["risk_level"] = self.risk_level.value
        d["recommended_interventions"] = [i.value for i in self.recommended_interventions]
        d["generated_at"] = self.generated_at.isoformat()
        return d


class PredictiveAnalyticsService:
    """Service for predicting student risk and recommending interventions."""

    def __init__(self):
        self.anomaly_detector: Optional[IsolationForest] = None
        self.dropout_classifier: Optional[RandomForestClassifier] = None
        self.struggle_classifier: Optional[GradientBoostingClassifier] = None
        self.scaler: Optional[StandardScaler] = None
        self.feature_names = StudentFeatures.feature_names()
        self._models_loaded = False
        self._load_or_train_models()

    def _load_or_train_models(self):
        try:
            self._load_models()
            self._models_loaded = True
            logger.info("Loaded existing predictive models")
        except FileNotFoundError:
            logger.info("No existing models found, training new ones...")
            self._train_models()
            self._save_models()
            self._models_loaded = True

    def _load_models(self):
        self.anomaly_detector = pickle.load(open(MODEL_DIR / "anomaly_detector.pkl", "rb"))
        self.dropout_classifier = pickle.load(open(MODEL_DIR / "dropout_classifier.pkl", "rb"))
        self.struggle_classifier = pickle.load(open(MODEL_DIR / "struggle_classifier.pkl", "rb"))
        self.scaler = pickle.load(open(MODEL_DIR / "scaler.pkl", "rb"))

    def _save_models(self):
        pickle.dump(self.anomaly_detector, open(MODEL_DIR / "anomaly_detector.pkl", "wb"))
        pickle.dump(self.dropout_classifier, open(MODEL_DIR / "dropout_classifier.pkl", "wb"))
        pickle.dump(self.struggle_classifier, open(MODEL_DIR / "struggle_classifier.pkl", "wb"))
        pickle.dump(self.scaler, open(MODEL_DIR / "scaler.pkl", "wb"))

    def _generate_synthetic_training_data(self, n_samples: int = 5000) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        np.random.seed(42)
        X = np.random.randn(n_samples, len(self.feature_names))

        X[:, 0] = np.clip(np.random.normal(85, 15, n_samples), 0, 100)
        X[:, 1] = np.clip(np.random.normal(82, 12, n_samples), 0, 100)
        X[:, 2] = np.random.normal(0, 5, n_samples)
        X[:, 3] = np.random.poisson(1, n_samples)
        X[:, 4] = np.clip(np.random.exponential(5, n_samples), 0, 50)
        X[:, 5] = np.clip(np.random.normal(70, 20, n_samples), 0, 100)
        X[:, 6] = np.clip(np.random.normal(68, 18, n_samples), 0, 100)
        X[:, 7] = np.random.normal(0, 5, n_samples)
        X[:, 8] = np.clip(np.random.beta(3, 1, n_samples) * 100, 0, 100)
        X[:, 9] = np.clip(np.random.exponential(2, n_samples), 0, 30)
        X[:, 10] = np.random.poisson(1, n_samples)
        X[:, 11] = np.clip(np.random.normal(5, 2, n_samples), 0, 20)
        X[:, 12] = np.clip(np.random.normal(45, 15, n_samples), 0, 180)
        X[:, 13] = np.random.poisson(10, n_samples)
        X[:, 14] = np.random.poisson(2, n_samples)
        X[:, 15] = np.clip(np.random.beta(2, 2, n_samples), 0, 1)
        X[:, 16] = np.random.poisson(1, n_samples)
        X[:, 17] = np.random.poisson(2, n_samples)
        X[:, 18] = np.clip(np.random.exponential(30, n_samples), 0, 365)
        X[:, 19] = np.random.randint(6, 13, n_samples)
        X[:, 20] = np.random.randint(0, 9, n_samples)
        X[:, 21] = np.random.randint(1, 36, n_samples)

        dropout_risk = (
            (X[:, 1] < 60) * 0.3 +
            (X[:, 6] < 40) * 0.3 +
            (X[:, 8] < 50) * 0.2 +
            (X[:, 15] < 0.3) * 0.1 +
            (X[:, 3] > 3) * 0.1
        )
        y_dropout = (dropout_risk + np.random.normal(0, 0.1, n_samples) > 0.5).astype(int)

        struggle_risk = (
            (X[:, 7] < -5) * 0.3 +
            (X[:, 10] > 2) * 0.2 +
            (X[:, 8] < 70) * 0.2 +
            (X[:, 5] < 50) * 0.2 +
            (X[:, 11] < 2) * 0.1
        )
        y_struggle = (struggle_risk + np.random.normal(0, 0.1, n_samples) > 0.4).astype(int)

        return X, y_dropout, y_struggle

    def _train_models(self):
        from sklearn.ensemble import IsolationForest, RandomForestClassifier, GradientBoostingClassifier
        from sklearn.metrics import roc_auc_score
        from sklearn.model_selection import train_test_split
        from sklearn.preprocessing import StandardScaler

        logger.info("Generating synthetic training data...")
        X, y_dropout, y_struggle = self._generate_synthetic_training_data(10000)

        X_train, X_test, y_dropout_train, y_dropout_test = train_test_split(
            X, y_dropout, test_size=0.2, random_state=42, stratify=y_dropout
        )
        _, _, y_struggle_train, y_struggle_test = train_test_split(
            X, y_struggle, test_size=0.2, random_state=42, stratify=y_struggle
        )

        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)

        normal_mask = (y_dropout_train == 0) & (y_struggle_train == 0)
        if normal_mask.sum() > 100:
            self.anomaly_detector = IsolationForest(
                contamination=0.1, random_state=42, n_estimators=200
            )
            self.anomaly_detector.fit(X_train_scaled[normal_mask])

        self.dropout_classifier = RandomForestClassifier(
            n_estimators=300, max_depth=15, min_samples_split=5,
            min_samples_leaf=2, class_weight="balanced", random_state=42, n_jobs=-1
        )
        self.dropout_classifier.fit(X_train_scaled, y_dropout_train)

        self.struggle_classifier = GradientBoostingClassifier(
            n_estimators=200, max_depth=8, learning_rate=0.05,
            subsample=0.8, random_state=42
        )
        self.struggle_classifier.fit(X_train_scaled, y_struggle_train)

        dropout_pred = self.dropout_classifier.predict_proba(X_test_scaled)[:, 1]
        struggle_pred = self.struggle_classifier.predict_proba(X_test_scaled)[:, 1]

        logger.info(f"Dropout AUC: {roc_auc_score(y_dropout_test, dropout_pred):.3f}")
        logger.info(f"Struggle AUC: {roc_auc_score(y_struggle_test, struggle_pred):.3f}")

    def _fetch_student_features(self, student_id: int) -> Optional[StudentFeatures]:
        try:
            now = datetime.utcnow()
            week_ago = now - timedelta(days=7)
            month_ago = now - timedelta(days=30)

            att_response = supabase.table("attendance").select("*").eq("student_id", student_id).order("date").execute()
            att_records = att_response.data or []

            recent_att = [r for r in att_records if datetime.fromisoformat(r["date"].replace("Z", "+00:00")) >= week_ago]
            att_7d = len([r for r in recent_att if r["status"] in ("PRESENT", "LATE")]) / max(len(recent_att), 1) * 100
            late_7d = len([r for r in recent_att if r["status"] == "LATE"]) / max(len(recent_att), 1) * 100

            month_att = [r for r in att_records if datetime.fromisoformat(r["date"].replace("Z", "+00:00")) >= month_ago]
            att_30d = len([r for r in month_att if r["status"] in ("PRESENT", "LATE")]) / max(len(month_att), 1) * 100

            if len(month_att) > 4:
                mid = len(month_att) // 2
                first_half = len([r for r in month_att[:mid] if r["status"] in ("PRESENT", "LATE")]) / max(mid, 1)
                second_half = len([r for r in month_att[mid:] if r["status"] in ("PRESENT", "LATE")]) / max(len(month_att) - mid, 1)
                att_trend = (second_half - first_half) * 100
            else:
                att_trend = 0

            consec_absent = 0
            for r in sorted(att_records, key=lambda x: x["date"], reverse=True):
                if r["status"] == "ABSENT":
                    consec_absent += 1
                else:
                    break

            marks_response = (supabase.table("assignment_submission").select("*")
                              .eq("student_id", student_id).order("submission_date").execute())
            marks_records = marks_response.data or []

            def since(cutoff):
                return [r for r in marks_records if r.get("submission_date")
                        and datetime.fromisoformat(r["submission_date"].replace("Z", "+00:00"))
                        .astimezone(timezone.utc).replace(tzinfo=None) >= cutoff]

            recent_marks = since(week_ago)
            month_marks = since(month_ago)

            avg_marks_7d = np.mean([(r.get("marks") or r.get("percentage") or 0) for r in recent_marks]) if recent_marks else 0
            avg_marks_30d = np.mean([(r.get("marks") or r.get("percentage") or 0) for r in month_marks]) if month_marks else 0

            if len(month_marks) > 3:
                mid = len(month_marks) // 2
                first_avg = np.mean([(r.get("marks") or r.get("percentage") or 0) for r in month_marks[:mid]])
                second_avg = np.mean([(r.get("marks") or r.get("percentage") or 0) for r in month_marks[mid:]])
                marks_trend = second_avg - first_avg
            else:
                marks_trend = 0

            total_assignments = len(marks_records)
            submitted = len([r for r in marks_records if r.get("submitted_at") or r.get("submission_date")])
            submission_rate = submitted / max(total_assignments, 1) * 100

            avg_delay = 0
            failed = len([r for r in marks_records if r.get("marks") is not None and r["marks"] < 40])

            profile_response = supabase.table("learning_profiles").select("learning_archetype").eq("user_id", student_id).order("created_at", desc=True).limit(1).execute()
            archetype = "balanced-adaptive"
            if profile_response.data:
                archetype = profile_response.data[0].get("learning_archetype", "balanced-adaptive")

            user_response = supabase.table("users").select("*").eq("id", student_id).execute()
            grade = 9
            months_enrolled = 12
            if user_response.data:
                u = user_response.data[0]
                if u.get("metadata", {}).get("grade"):
                    grade = u["metadata"]["grade"]
                if u.get("created_at"):
                    created = datetime.fromisoformat(u["created_at"].replace("Z", "+00:00"))
                    months_enrolled = max(1, int((now - created).days / 30))

            risk_events = 0
            intervention_count = 0
            parent_response_rate = 0.5
            login_freq = 5
            session_duration = 45
            resource_access = 10
            forum_participation = 2

            return StudentFeatures(
                student_id=student_id,
                attendance_rate_7d=att_7d,
                attendance_rate_30d=att_30d,
                attendance_trend=att_trend,
                consecutive_absences=consec_absent,
                late_rate=late_7d,
                avg_marks_7d=avg_marks_7d,
                avg_marks_30d=avg_marks_30d,
                marks_trend=marks_trend,
                submission_rate=submission_rate,
                avg_submission_delay=avg_delay,
                failed_assignments=failed,
                login_frequency_7d=login_freq,
                session_duration_avg=session_duration,
                resource_access_count=resource_access,
                forum_participation=forum_participation,
                parent_response_rate=parent_response_rate,
                risk_events_30d=risk_events,
                intervention_count_90d=intervention_count,
                last_intervention_days=90,
                grade_level=grade,
                learning_archetype=archetype,
                months_enrolled=months_enrolled
            )

        except Exception as e:
            logger.error(f"Error fetching features for student {student_id}: {e}")
            return None

    def predict_risk(self, student_id: int) -> Optional[PredictionResult]:
        features = self._fetch_student_features(student_id)
        if not features:
            return None

        if not self._models_loaded:
            self._load_or_train_models()

        X = features.to_array().reshape(1, -1)
        X_scaled = self.scaler.transform(X)

        anomaly_score = 0
        if self.anomaly_detector:
            anomaly_score = -self.anomaly_detector.decision_function(X_scaled)[0]

        dropout_prob = 0.0
        if self.dropout_classifier:
            dropout_prob = self.dropout_classifier.predict_proba(X_scaled)[0][1]

        struggle_prob = 0.0
        if self.struggle_classifier:
            struggle_prob = self.struggle_classifier.predict_proba(X_scaled)[0][1]

        max_prob = max(dropout_prob, struggle_prob)
        if max_prob > 0.8 or anomaly_score > 1.5:
            risk_level = RiskLevel.CRITICAL
        elif max_prob > 0.6 or anomaly_score > 0.8:
            risk_level = RiskLevel.HIGH
        elif max_prob > 0.4 or anomaly_score > 0.3:
            risk_level = RiskLevel.MEDIUM
        else:
            risk_level = RiskLevel.LOW

        risk_factors = self._identify_risk_factors(features, dropout_prob, struggle_prob)
        interventions = self._recommend_interventions(features, risk_level, dropout_prob, struggle_prob)

        confidence = min(0.95, 0.5 + (max_prob * 0.3) + (1 - anomaly_score / 2) * 0.2)

        return PredictionResult(
            student_id=student_id,
            risk_level=risk_level,
            dropout_probability=float(dropout_prob),
            struggle_probability=float(struggle_prob),
            key_risk_factors=risk_factors,
            recommended_interventions=interventions,
            confidence=confidence,
            prediction_horizon_days=14
        )

    def _identify_risk_factors(self, features: StudentFeatures, dropout_prob: float, struggle_prob: float) -> List[str]:
        factors = []

        if features.attendance_rate_30d < 60:
            factors.append(f"Critically low attendance ({features.attendance_rate_30d:.0f}% last 30 days)")
        elif features.attendance_rate_30d < 75:
            factors.append(f"Below-threshold attendance ({features.attendance_rate_30d:.0f}% last 30 days)")

        if features.consecutive_absences >= 3:
            factors.append(f"{features.consecutive_absences} consecutive days absent")

        if features.avg_marks_30d < 40:
            factors.append(f"Failing average marks ({features.avg_marks_30d:.0f}%)")
        elif features.avg_marks_30d < 55:
            factors.append(f"Below-average marks ({features.avg_marks_30d:.0f}%)")

        if features.marks_trend < -10:
            factors.append(f"Sharp decline in performance ({features.marks_trend:.0f}% drop)")

        if features.submission_rate < 50:
            factors.append(f"Low assignment submission rate ({features.submission_rate:.0f}%)")

        if features.failed_assignments > 2:
            factors.append(f"{features.failed_assignments} failed assignments recently")

        if features.parent_response_rate < 0.3:
            factors.append("Low parent engagement with communications")

        if features.login_frequency_7d < 2:
            factors.append("Very low platform engagement")

        if dropout_prob > 0.7:
            factors.append("High dropout risk detected by ML model")

        if struggle_prob > 0.7:
            factors.append("High academic struggle risk detected by ML model")

        return factors[:5]

    def _recommend_interventions(
        self,
        features: StudentFeatures,
        risk_level: RiskLevel,
        dropout_prob: float,
        struggle_prob: float
    ) -> List[InterventionType]:
        interventions = []

        if features.attendance_rate_30d < 75 or features.consecutive_absences >= 2:
            interventions.append(InterventionType.ATTENDANCE_CONTRACT)
            interventions.append(InterventionType.PARENT_MEETING)

        if struggle_prob > 0.6 or features.avg_marks_30d < 55:
            interventions.append(InterventionType.TUTORING)
            interventions.append(InterventionType.STUDY_PLAN)

        if features.failed_assignments > 1:
            interventions.append(InterventionType.PEER_MENTOR)

        if features.login_frequency_7d < 3:
            interventions.append(InterventionType.ENGAGEMENT_BOOST)

        if features.parent_response_rate < 0.4:
            interventions.append(InterventionType.PARENT_MEETING)

        if risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            if InterventionType.COUNSELING not in interventions:
                interventions.append(InterventionType.COUNSELING)
            if InterventionType.SCHEDULE_ADJUSTMENT not in interventions:
                interventions.append(InterventionType.SCHEDULE_ADJUSTMENT)

        seen = set()
        unique = []
        for i in interventions:
            if i not in seen:
                seen.add(i)
                unique.append(i)
        return unique[:4]

    def predict_batch(self, student_ids: List[int]) -> List[PredictionResult]:
        results = []
        for sid in student_ids:
            pred = self.predict_risk(sid)
            if pred:
                results.append(pred)
        return results

    def get_risk_heatmap(self, student_ids: List[int]) -> Dict[str, Any]:
        predictions = self.predict_batch(student_ids)

        heatmap = {
            "students": [],
            "summary": {"total": len(predictions), "critical": 0, "high": 0, "medium": 0, "low": 0},
            "top_risks": [],
            "recommended_actions": []
        }

        for pred in predictions:
            level = pred.risk_level.value
            heatmap["summary"][level] += 1

            heatmap["students"].append({
                "student_id": pred.student_id,
                "risk_level": level,
                "dropout_prob": round(pred.dropout_probability, 3),
                "struggle_prob": round(pred.struggle_probability, 3),
                "top_factor": pred.key_risk_factors[0] if pred.key_risk_factors else "No significant risks",
                "interventions": [i.value for i in pred.recommended_interventions]
            })

            if pred.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                heatmap["top_risks"].append({
                    "student_id": pred.student_id,
                    "level": level,
                    "factors": pred.key_risk_factors[:2],
                    "interventions": [i.value for i in pred.recommended_interventions[:2]]
                })

        heatmap["top_risks"].sort(key=lambda x: (x["level"] == "critical", x["level"] == "high"), reverse=True)
        heatmap["top_risks"] = heatmap["top_risks"][:10]

        return heatmap

    async def broadcast_risk_update(self, student_id: int):
        prediction = self.predict_risk(student_id)
        if not prediction:
            return

        await manager.broadcast_to_student_rooms(
            student_ids=[student_id],
            event=EventType.RISK_SCORE_UPDATED,
            data=prediction.to_dict()
        )

        if prediction.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            await manager.broadcast_to_student_rooms(
                student_ids=[student_id],
                event=EventType.INTERVENTION_SUGGESTED,
                data={
                    "student_id": student_id,
                    "risk_level": prediction.risk_level.value,
                    "interventions": [i.value for i in prediction.recommended_interventions],
                    "factors": prediction.key_risk_factors
                }
            )

    def retrain_with_feedback(self, student_id: int, actual_outcome: Dict[str, Any]):
        logger.info(f"Feedback for student {student_id}: {actual_outcome}")


# Lazy initialization - models loaded on first use
predictive_service = None

def get_predictive_service():
    global predictive_service
    if predictive_service is None:
        predictive_service = PredictiveAnalyticsService()
    return predictive_service
