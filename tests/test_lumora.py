from unittest.mock import MagicMock
from types import SimpleNamespace
import pymupdf
from app.services import admissions_kiosk_service as ks
from app.services import discovery_test_service as ds


def test_subject_to_pdf(monkeypatch,tmp_path):
    query=MagicMock()
    for method in ("eq","select","update","insert","order","limit","upsert"):
        getattr(query,method).return_value=query
    query.execute.return_value=SimpleNamespace(data=[dict(id=1,metadata={})])
    monkeypatch.setattr(ds.supabase,"table",lambda table:query)
    monkeypatch.setattr(ks,"admissions_repository",MagicMock())
    pdf=ks.learning_dna_certificate_service
    monkeypatch.setattr(pdf,"output_dir",str(tmp_path))
    monkeypatch.setattr(pdf,"_persist_certificate_metadata",MagicMock())
    service=ks.AdmissionsKioskService()
    session=service.create_kiosk_session(1,"Example","test")["session_id"]
    state=service.start_discovery_test(session,"Mathematics")["test_data"]
    for _ in range(5):
        state=service.submit_discovery_answer(session,state["current_question"]["question_id"],"B")["next_question"]
    assert state["completed"]
    profile=service.generate_learning_profile(session)
    assert "Mathematics" in profile["learning_profile"]["learning_archetype"]
    result=service.generate_certificate(session)["certificate"]
    with pymupdf.open(result["file_path"]) as doc:
        assert "Mathematics" in doc[0].get_text()
    monkeypatch.setattr(ks,"send_certificate_delivery",lambda **kwargs:dict(success=True,sid="mock"))
    assert service.deliver_certificate(session)["delivery"]["sid"]=="mock"

