"""Student roster backed by the same user IDs used by the agents."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from postgrest.exceptions import APIError

from app.api.auth import get_current_user
from db import supabase
from app.api.academics import router as academic_router

router = APIRouter(tags=["Student roster"])
PUBLIC = "id,username,role,school_id"
DETAILS = PUBLIC + ",email,is_active,last_login"


def require_admin(user=Depends(get_current_user)):
    if user.get("role") != "admin" or user.get("is_active") is False:
        raise HTTPException(403, "An active administrator account is required.")


router.include_router(academic_router, dependencies=[Depends(require_admin)])


class Student(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    username: str = Field(min_length=1, max_length=100, pattern=r"^[^<>\x00-\x1f]+$")
    email: EmailStr | None = None
    school_id: int | None = Field(default=None, gt=0, le=2147483647)


def read_rows(active_students=False):
    rows = []
    while True:
        query = supabase.table("users").select(PUBLIC if active_students else DETAILS)
        if active_students:
            query = query.eq("role", "student").eq("is_active", True)
        page = query.order("id").range(len(rows), len(rows) + 499).execute().data
        rows.extend(page)
        if len(page) < 500:
            return {"data": rows, "count": len(rows)}


@router.get("/students")
def students():
    return read_rows(True)


@router.get("/users", dependencies=[Depends(require_admin)])
def users():
    return read_rows()


def commit(query):
    try:
        rows = query.execute().data
    except APIError as exc:
        if exc.code == "23505":
            raise HTTPException(409, "That username or email is already in use.") from exc
        if exc.code in ("23503", "23514", "23502", "22001"):
            raise HTTPException(422, "Check the school ID and student details.") from exc
        raise HTTPException(502, "Database write failed. Refresh the roster before retrying.") from exc
    if not rows:
        raise HTTPException(409, "Student unavailable or status changed. Refresh the roster.")
    return {"data": {key: rows[0].get(key) for key in DETAILS.split(",")}}


def change(student_id, fields, active=True):
    query = supabase.table("users").update(fields).eq("id", student_id)
    return commit(query.eq("role", "student").eq("is_active", active))


@router.post("/students", status_code=201, dependencies=[Depends(require_admin)])
def add_student(student: Student):
    return commit(supabase.table("users").insert(
        dict(student.model_dump(), role="student", is_active=True)))


@router.put("/students/{student_id}", dependencies=[Depends(require_admin)])
def edit_student(student_id: int, student: Student):
    return change(student_id, student.model_dump())


@router.delete("/students/{student_id}", dependencies=[Depends(require_admin)])
def remove_student(student_id: int):
    return change(student_id, {"is_active": False})


@router.post("/students/{student_id}/restore", dependencies=[Depends(require_admin)])
def restore_student(student_id: int):
    return change(student_id, {"is_active": True}, active=False)

