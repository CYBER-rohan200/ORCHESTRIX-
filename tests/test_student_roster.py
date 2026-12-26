from unittest.mock import MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api import students


def test_roster(monkeypatch):
    app = FastAPI()
    app.include_router(students.router)
    api = TestClient(app)
    db = MagicMock()
    monkeypatch.setattr(students, "supabase", db)
    table = db.table.return_value
    payload = dict(username="Example", email=None, school_id=101)
    assert api.post("/students", json=payload).status_code in (401, 403)
    for role in ("parent", "student"):
        app.dependency_overrides[students.get_current_user] = lambda: {"role": role}
        assert api.delete("/students/23").status_code == 403
    app.dependency_overrides[students.get_current_user] = lambda: {"role": "admin"}
    for invalid in (dict(role="admin"), dict(username="  "), dict(school_id=-1), dict(email="bad")):
        assert api.post("/students", json=payload | invalid).status_code == 422
    db.table.assert_not_called()

    row = dict(payload, id=23, role="student", is_active=True, password_hash="private")
    table.insert.return_value.execute.return_value.data = [row]
    result = api.post("/students", json=payload)
    assert result.status_code == 201 and "password_hash" not in result.text
    table.insert.assert_called_once_with(dict(payload, role="student", is_active=True))
    query = table.update.return_value
    query.eq.return_value = query
    for method, path, patch, active in [
        ("PUT", "/students/23", dict(payload, username="New"), True),
        ("DELETE", "/students/23", {"is_active": False}, True),
        ("POST", "/students/23/restore", {"is_active": True}, False)
    ]:
        query.reset_mock()
        query.execute.return_value.data = [row | patch]
        result = api.request(method, path, json=patch if method == "PUT" else None)
        assert result.status_code == 200
        table.update.assert_called_with(patch)
        query.eq.assert_any_call("role", "student")
        query.eq.assert_any_call("id", 23)
        query.eq.assert_any_call("is_active", active)
    query.execute.return_value.data = []
    assert api.delete("/students/99").status_code == 409
    listing = table.select.return_value
    listing.eq.return_value = listing
    listing.order.return_value.range.return_value.execute.return_value.data = []
    assert api.get("/students").json() == {"data": [], "count": 0}
    listing.eq.assert_any_call("role", "student")
    listing.eq.assert_any_call("is_active", True)

