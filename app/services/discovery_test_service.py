from threading import RLock
from app.services.question_sets import SUBJECTS, draw
import time
import uuid
from dataclasses import dataclass
from typing import Any

from db import supabase




TARGET_DIMENSIONS = [
    "logical_reasoning",
    "creativity",
    "analytical_thinking",
    "communication",
    "problem_solving",
]
TIME_LIMIT_SECONDS = 120
TOTAL_QUESTIONS = 5


@dataclass
class DiscoverySession:
    session_id: str
    user_id: int
    parent_phone: str | None
    started_at: float
    asked_dimensions: list[str]
    answers: list[dict[str, Any]]
    paper: list[dict]
    subject: str
    db_id: int
    current_question: dict[str, Any] | None = None
    completed: bool = False
    final_result: dict[str, Any] | None = None


class DiscoveryTestService:
    def __init__(self):
        self._lock = RLock()
        self._sessions: dict[str, DiscoverySession] = {}
        self._question_bank = self._build_question_bank()

    def _build_question_bank(self) -> dict[str, dict[str, dict[str, Any]]]:
        # easy/advanced variants provide adaptive behavior while keeping
        # one question per skill dimension in a 5-question flow.
        return {
            "logical_reasoning": {
                "easy": {
                    "question_id": "LR-E1",
                    "question": "If all apples are fruits and some fruits are yellow, which statement is always true?",
                    "options": [
                        {"id": "A", "text": "Some apples are yellow", "value": 2},
                        {"id": "B", "text": "All apples are fruits", "value": 5},
                        {"id": "C", "text": "All fruits are apples", "value": 1},
                        {"id": "D", "text": "No apples are fruits", "value": 1},
                    ],
                },
                "advanced": {
                    "question_id": "LR-A1",
                    "question": "Pattern: 2, 6, 12, 20, 30, ?",
                    "options": [
                        {"id": "A", "text": "40", "value": 4},
                        {"id": "B", "text": "42", "value": 5},
                        {"id": "C", "text": "44", "value": 2},
                        {"id": "D", "text": "48", "value": 1},
                    ],
                },
            },
            "creativity": {
                "easy": {
                    "question_id": "CR-E1",
                    "question": "You must teach fractions to a friend. What is your first approach?",
                    "options": [
                        {"id": "A", "text": "Use pizza slices and drawings", "value": 5},
                        {"id": "B", "text": "Read textbook definitions only", "value": 2},
                        {"id": "C", "text": "Skip visuals and give formulas", "value": 1},
                        {"id": "D", "text": "Avoid teaching it", "value": 1},
                    ],
                },
                "advanced": {
                    "question_id": "CR-A1",
                    "question": "A school event has zero budget. What is your best idea?",
                    "options": [
                        {"id": "A", "text": "Cancel the event", "value": 1},
                        {"id": "B", "text": "Reuse materials and crowdsource ideas", "value": 5},
                        {"id": "C", "text": "Wait for funding", "value": 2},
                        {"id": "D", "text": "Repeat last year's plan without changes", "value": 2},
                    ],
                },
            },
            "analytical_thinking": {
                "easy": {
                    "question_id": "AT-E1",
                    "question": "Your test score dropped this month. What do you do first?",
                    "options": [
                        {"id": "A", "text": "Blame luck", "value": 1},
                        {"id": "B", "text": "Compare topics, mistakes, and study time", "value": 5},
                        {"id": "C", "text": "Ignore it", "value": 1},
                        {"id": "D", "text": "Study randomly", "value": 2},
                    ],
                },
                "advanced": {
                    "question_id": "AT-A1",
                    "question": "Which is the best way to decide between two study methods?",
                    "options": [
                        {"id": "A", "text": "Use whichever friends prefer", "value": 2},
                        {"id": "B", "text": "Run a 1-week trial and compare outcomes", "value": 5},
                        {"id": "C", "text": "Pick one without tracking results", "value": 1},
                        {"id": "D", "text": "Switch methods every hour", "value": 1},
                    ],
                },
            },
            "communication": {
                "easy": {
                    "question_id": "CM-E1",
                    "question": "A teammate misunderstands your point in class discussion. You:",
                    "options": [
                        {"id": "A", "text": "Repeat louder only", "value": 2},
                        {"id": "B", "text": "Rephrase with examples and ask for feedback", "value": 5},
                        {"id": "C", "text": "Stop contributing", "value": 1},
                        {"id": "D", "text": "Complain after class", "value": 1},
                    ],
                },
                "advanced": {
                    "question_id": "CM-A1",
                    "question": "You must present a complex idea in 2 minutes. Best strategy?",
                    "options": [
                        {"id": "A", "text": "State data quickly without structure", "value": 2},
                        {"id": "B", "text": "Use intro, key points, and one example", "value": 5},
                        {"id": "C", "text": "Read slides word-for-word", "value": 1},
                        {"id": "D", "text": "Skip audience questions", "value": 1},
                    ],
                },
            },
            "problem_solving": {
                "easy": {
                    "question_id": "PS-E1",
                    "question": "Your group project is delayed. What do you do first?",
                    "options": [
                        {"id": "A", "text": "Break tasks, prioritize, set deadlines", "value": 5},
                        {"id": "B", "text": "Wait and hope", "value": 1},
                        {"id": "C", "text": "Do nothing until teacher asks", "value": 1},
                        {"id": "D", "text": "Start over without planning", "value": 2},
                    ],
                },
                "advanced": {
                    "question_id": "PS-A1",
                    "question": "A solution fails twice. Best next step?",
                    "options": [
                        {"id": "A", "text": "Use root-cause analysis and test alternatives", "value": 5},
                        {"id": "B", "text": "Give up", "value": 1},
                        {"id": "C", "text": "Keep repeating same solution", "value": 1},
                        {"id": "D", "text": "Ask someone else to solve it", "value": 2},
                    ],
                },
            },
        }

    def get_seed_questions(self) -> list[dict[str, Any]]:
        questions: list[dict[str, Any]] = []
        for dimension in TARGET_DIMENSIONS:
            questions.append(
                {
                    "dimension": dimension,
                    "easy": self._sanitize_question(self._question_bank[dimension]["easy"]),
                    "advanced": self._sanitize_question(self._question_bank[dimension]["advanced"]),
                }
            )
        return questions

    def start_test(self, user_id: int, parent_phone: str | None = None, subject: str = "Mixed"):
        if subject not in SUBJECTS:
            raise ValueError("Choose a listed discovery subject.")
        with self._lock:
            prior = (supabase.table("discovery_tests").select("metadata")
                     .eq("user_id", user_id).eq("metadata->>subject",subject)
                     .order("created_at",desc=True).limit(1).execute().data)
            previous = (prior[0]["metadata"] or {}).get("prompts",[]) if prior else []
            paper = draw(subject,previous)
            token = str(uuid.uuid4())
            row = supabase.table("discovery_tests").insert({
                "session_id":token,"user_id":user_id,"parent_phone":parent_phone,
                "status":"in_progress","time_limit_seconds":TIME_LIMIT_SECONDS,
                "metadata":{"source":"discovery_test_service","subject":subject,
                            "prompts":[q["question"] for q in paper]}
            }).execute().data
            if not row:
                raise RuntimeError("The database did not confirm test creation.")
            session = DiscoverySession(token,user_id,parent_phone,time.time(),[],[],
                                       paper=paper,subject=subject,db_id=row[0]["id"])
            self._sessions[token] = session
            return self._next(session)

    def _next(self, session):
        q = session.paper[len(session.answers)]
        session.current_question = {k:v for k,v in q.items() if k!="correct"}
        return {**self._session_payload(session),"subject":session.subject}

    def submit_answer(self, session_id, question_id, selected_option_id):
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                raise ValueError("Unknown session. Start a new test.")
            if session.completed:
                return session.final_result
            if len(session.answers)==TOTAL_QUESTIONS:
                return self.finalize_submission(session_id)
            if time.time()-session.started_at > TIME_LIMIT_SECONDS:
                raise ValueError("Time limit exceeded. Start a new test.")
            q = session.paper[len(session.answers)]
            if q["question_id"] != question_id:
                raise ValueError("This question is no longer active.")
            option = next((o for o in q["options"] if o["id"]==selected_option_id),None)
            if not option:
                raise ValueError("Select a valid answer.")
            score = 5 if option["text"] == q["correct"] else 1
            answer = dict(question_id=question_id,dimension=q["dimension"],
                          selected_option_id=selected_option_id,score=score,answer_text=option["text"])
            written = supabase.table("test_responses").insert(dict(answer,
                discovery_test_id=session.db_id,question_number=len(session.answers)+1,
                difficulty=q["difficulty"])).execute().data
            if not written:
                raise RuntimeError("Answer was not saved.")
            session.answers.append(answer)
            if len(session.answers)==TOTAL_QUESTIONS:
                return self.finalize_submission(session_id)
            return self._next(session)

    def finalize_submission(self,session_id):
        session = self._sessions.get(session_id)
        if not session or len(session.answers)!=TOTAL_QUESTIONS:
            raise ValueError("Complete all five questions first.")
        if session.completed:
            return session.final_result
        review = [dict(topic=q["dimension"],question=q["question"],selected=a["answer_text"],
                       correct=q["correct"],passed=a["score"]==5)
                  for a,q in zip(session.answers,session.paper)]
        passed = [r["topic"] for r in review if r["passed"]]
        missed = [r["topic"] for r in review if not r["passed"]]
        scores = {r["topic"]:100 if r["passed"] else 0 for r in review}
        tips = ["Review "+topic+" and solve a similar question without hints." for topic in missed]
        if not tips:
            tips = ["Try a harder example and explain the solution to a classmate."]
        result = dict(session_id=session_id,completed=True,subject=session.subject,review=review,
                      correct_count=len(passed),total_questions=TOTAL_QUESTIONS,
                      completed_in_seconds=int(time.time()-session.started_at),scores=scores,
                      learning_style="Subject practice",strengths=passed,recommendations=tips)
        self._persist_attempt(session,result,result["completed_in_seconds"])
        session.final_result = result
        session.completed = True
        return result

    def _persist_attempt(self,session,result,elapsed):
        from datetime import datetime, timezone
        result_data = dict(status="completed",completed_at=datetime.now(timezone.utc).isoformat(),
            metadata=dict(source="discovery_test_service",subject=session.subject,
                          prompts=[q["question"] for q in session.paper],scores=result["scores"],
                          correct_count=result["correct_count"],elapsed_seconds=elapsed))
        if not supabase.table("discovery_tests").update(result_data).eq("id",session.db_id).execute().data:
            raise RuntimeError("Test completion was not confirmed.")

    def get_session_context(self,session_id):
        session = self._sessions.get(session_id)
        if session is None:
            raise ValueError("Invalid test session.")
        return dict(session_id=session_id,user_id=session.user_id,subject=session.subject,
                    completed=session.completed,parent_phone=session.parent_phone,
                    answers=[dict(dimension=q["dimension"],question_id=q["question_id"],
                                  answer=q["question"]+" — "+a["answer_text"])
                             for q,a in zip(session.paper,session.answers)],
                    final_result=session.final_result)



    def _sanitize_question(self, question: dict[str, Any]) -> dict[str, Any]:
        return {
            "question_id": question["question_id"],
            "question": question["question"],
            "options": [{"id": x["id"], "text": x["text"]} for x in question["options"]],
        }

    def _session_payload(self, session: DiscoverySession) -> dict[str, Any]:
        elapsed = int(time.time() - session.started_at)
        return {
            "session_id": session.session_id,
            "user_id": session.user_id,
            "time_limit_seconds": TIME_LIMIT_SECONDS,
            "remaining_seconds": max(0, TIME_LIMIT_SECONDS - elapsed),
            "questions_answered": len(session.answers),
            "total_questions": TOTAL_QUESTIONS,
            "completed": session.completed,
            "current_question": session.current_question,
        }


discovery_test_service = DiscoveryTestService()
