from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
import pymupdf

from app.api import hub
from app.services import hub_coach as coach
from app.services.hub_data import summarize, warnings
from app.services.discovery_test_service import DiscoveryTestService
from app.services.question_sets import SUBJECTS
from app.agents.pdf_agent import report


def example(i, mark):
    return dict(id=i,username=f"student_{i}",name=f"Learner {i}",school_id=101,
                results=[dict(subject="Math",marks=mark,submission_date="2026-05-01")],
                days=[dict(date=f"2026-05-0{k}",status=status) for k,status in enumerate(
                    ["PRESENT","LATE","ABSENT"],1)])


def test_data():
    from app.services.hub_data import percent
    assert percent(77.25)=="77.3%"
    student=example(1,0)
    s=summarize(student)
    assert round(s["attendance"],1)==66.7 and s["marks"]==0 and len(warnings(s))==2
    assert warnings(summarize(dict(days=[],results=[])))==[]
    assert summarize(student,start="2026-05-02")["attendance"]==50
    assert summarize(student,subject="English")["marks"] is None


def test_coach(monkeypatch):
    roster={i:example(i,30*i) for i in (1,2,3)}
    monkeypatch.setattr(coach,"load",lambda:roster)
    monkeypatch.setattr(coach,"curriculum",lambda q:[("Lesson 1","A reference")])
    plan=coach.Plan(task="rank",cohort=True,limit=2)
    monkeypatch.setattr(coach,"interpret",lambda *args:plan)
    result=coach.answer("Top two",1,[])
    assert result["bars"]==[["Learner 3 (#3)",90],["Learner 2 (#2)",60]]
    plan.task="compare"
    assert len(coach.answer("student_1 and Learner 3",None,[])["bars"])==2
    plan.task="lesson"
    plan.explanation="A useful explanation."
    assert coach.answer("Explain",None,[])["sources"]==["Lesson 1"]


@pytest.mark.parametrize("subject",SUBJECTS)
def test_attempts(subject,monkeypatch):
    service=DiscoveryTestService()
    query=MagicMock()
    monkeypatch.setattr("app.services.discovery_test_service.supabase.table",lambda t:query)
    for method in ("select","eq","order","limit","insert","update"):
        getattr(query,method).return_value=query
    previous=[]
    for _ in range(3):
        query.execute.return_value=SimpleNamespace(data=[dict(id=12,metadata={"prompts":previous})])
        state=service.start_test(7,subject=subject)
        paper=service._sessions[state["session_id"]].paper
        assert not set(previous).intersection(q["question"] for q in paper)
        previous=[q["question"] for q in paper]
        assert len(set(previous))==5
        for q in paper:
            assert "correct" not in state["current_question"]
            assert subject=="Mixed" or subject==q["area"]
            assert len({o["text"] for o in q["options"]})==4
            key=next(o["id"] for o in q["options"] if o["text"]==q["correct"])
            state=service.submit_answer(state["session_id"],q["question_id"],key)
        assert state["correct_count"]==5 and len(state["review"])==5


def test_reports():
    for row in [example(1,0),dict(example(1,22),days=[],results=[])]:
        with pymupdf.open(stream=report(row),filetype="pdf") as doc:
            assert len(doc)==2
            assert "Subject averages" in doc[0].get_text()
            assert "Attendance breakdown" in doc[1].get_text()


def test_alert_requires_current_approval(monkeypatch):
    row=example(1,25)
    send=MagicMock(return_value={"success":True,"sid":"sample"})
    monkeypatch.setattr(hub,"send_whatsapp_message",send)
    monkeypatch.setattr(hub,"get_parent_phone",lambda _: "example")
    live=hub.summary(row)
    send.assert_not_called()
    with pytest.raises(hub.HTTPException):
        hub.send(1,hub.Approval(alert="other",recipient="example"),row)
    send.assert_not_called()
    assert "pending" in hub.send(1,hub.Approval(alert=live["alert"],recipient="example"),row)["status"]
    send.assert_called_once()


def test_image_adapter(monkeypatch):
    fake=MagicMock()
    fake.models.generate_content.return_value=SimpleNamespace(parts=[
        SimpleNamespace(inline_data=SimpleNamespace(mime_type="image/png",data=b"demo"))])
    monkeypatch.setattr("app.agents.ai_agent.client",fake)
    assert hub.illustrate(hub.Illustration(concept="Fractions"))["mime"]=="image/png"

