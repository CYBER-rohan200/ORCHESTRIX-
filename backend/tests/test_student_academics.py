from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from app.api import academics, students


class Query:
    def __init__(self, rows):
        self.rows = rows
        self.filters = {}
        self.action = "select"

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def select(self, *args, **kwargs):
        return self

    order = range = limit = select

    def insert(self, data):
        self.action, self.body = "insert", data
        return self

    def update(self, data):
        self.action, self.body = "update", data
        return self

    def delete(self):
        self.action = "delete"
        return self

    def upsert(self, data, on_conflict):
        self.rows[:] = [r for r in self.rows if r[on_conflict] != data[on_conflict]]
        return self.insert(data)

    def execute(self):
        found = [r for r in self.rows if self.filters.items() <= r.items()]
        if self.action == "insert":
            found = [{"id": len(self.rows)+1, **self.body}]
            self.rows.extend(found)
        if self.action == "update":
            for row in found:
                row.update(self.body)
        if self.action == "delete":
            for row in found:
                self.rows.remove(row)
        return SimpleNamespace(data=found)


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(students.router)
    tables = {"users": [dict(id=i, role="student", is_active=i != 3) for i in (1,2,3)]}
    monkeypatch.setattr(academics,"supabase",SimpleNamespace(table=lambda name: Query(tables.setdefault(name, []))))
    api = TestClient(app)
    assert api.get("/students/1/records").status_code in (401,403)
    app.dependency_overrides[students.get_current_user] = lambda: {"role":"parent"}
    assert api.get("/students/1/records").status_code == 403
    app.dependency_overrides[students.get_current_user] = lambda: {"role":"admin"}
    assert api.get("/students/3/records").status_code == 404
    return api


@pytest.mark.parametrize("kind,entry,edit,invalid", [
    ("attendance",dict(date="2026-01-01",status="PRESENT"),dict(status="LATE"),dict(status="UNKNOWN")),
    ("marks",dict(subject="Math",marks=0,submission_date="2026-01-01"),dict(marks=100),dict(marks=101))
])
def test_history(client, kind, entry, edit, invalid):
    path = "/students/1/" + kind
    assert client.post(path,json=entry | invalid).status_code == 422
    assert client.post(path,json=entry | {"student_id":2}).status_code == 422
    response = client.post(path,json=entry)
    assert response.status_code == 201
    if kind == "attendance":
        assert client.post(path,json=entry).status_code == 409
    else:
        assert response.json()["data"]["marks"] == 0
    other = "/students/2/" + kind + "/1"
    assert client.put(other,json=entry | edit).status_code in (404,409)
    assert client.delete(other).status_code == 409
    assert client.put(path+"/1",json=entry | edit).status_code == 200
    data = client.get("/students/1/records").json()["data"]
    assert edit.items() <= data[kind][0].items()
    assert client.delete(path+"/1").status_code == 200
    assert not client.get("/students/1/records").json()["data"][kind]


def test_contact(client):
    for name in ("Example", "Updated"):
        result = client.put("/students/1/contact",json={"full_name":name,"phone":None})
        assert result.status_code == 200
        assert client.get("/students/1/records").json()["data"]["contact"]["full_name"] == name
    assert not client.get("/students/2/records").json()["data"]["contact"]
