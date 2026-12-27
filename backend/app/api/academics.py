"""Manage a student's contact details and individual academic records."""
from datetime import date as Day, datetime, timezone
from threading import Lock
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, Field

from db import supabase

router = APIRouter(prefix="/students/{student_id}", tags=["Student records"])
Kind = Literal["marks", "attendance"]
TABLE = {"marks": "assignment_submission", "attendance": "attendance"}
attendance_lock = Lock()


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Contact(Input):
    full_name: str | None = Field(max_length=120, pattern=r"^[^<>\x00-\x1f]+$")
    phone: str | None = Field(max_length=30, pattern=r"^\+?[0-9][0-9 ()-]{5,28}$")


class Mark(Input):
    subject: str = Field(min_length=1, max_length=100, pattern=r"^[^<>\x00-\x1f]+$")
    marks: int = Field(strict=True, ge=0, le=100)
    submission_date: Day


class Attendance(Input):
    date: Day
    status: Literal["PRESENT", "LATE", "ABSENT"]


def active_student(student_id: int):
    rows = (supabase.table("users").select("id,username,email,school_id,last_login,institution_code")
            .eq("id", student_id).eq("role", "student").eq("is_active", True).execute().data)
    if not rows:
        raise HTTPException(404, "Active student not found. Refresh the roster.")
    return rows[0]


def write(query):
    try:
        rows = query.execute().data
    except APIError as exc:
        if exc.code == "23505":
            raise HTTPException(409, "A matching record already exists. Refresh and edit it.") from exc
        raise HTTPException(502, "Database rejected the change. Refresh and check your entries.") from exc
    if not rows:
        raise HTTPException(409, "Record unavailable. Refresh and try again.")
    return {"data": rows[0]}


@router.get("/records")
def records(student=Depends(active_student)):
    sid = student["id"]
    contacts = supabase.table("user_profiles").select("full_name,phone").eq("id", sid).execute().data
    parents = (supabase.table("parent_student_link").select("parent_id,users!parent_id(username,email)")
               .eq("student_id", sid).execute().data)
    result = {"student": student, "contact": contacts[0] if contacts else {}, "parents": parents}
    profiles = (supabase.table("learning_profiles")
                .select("learning_style,learning_archetype,strengths,growth_areas,subject_recommendations,created_at")
                .eq("user_id", sid).order("created_at", desc=True).limit(1).execute().data)
    result["learning"] = profiles[0] if profiles else None
    for key, table in TABLE.items():
        rows = []
        while True:
            page = (supabase.table(table).select("*").eq("student_id", sid).order("id")
                    .range(len(rows), len(rows) + 499).execute().data)
            rows.extend(page)
            if len(page) < 500:
                break
        result[key] = rows
    return {"data": result}


@router.put("/contact")
def update_contact(contact: Contact, student=Depends(active_student)):
    return write(supabase.table("user_profiles").upsert({
        **contact.model_dump(), "id": student["id"], "updated_at": datetime.now(timezone.utc).isoformat()
    }, on_conflict="id"))


def persist(kind, sid, fields, record_id):
    table = supabase.table(TABLE[kind])
    if record_id is None:
        return write(table.insert(dict(fields, student_id=sid)))
    return write(table.update(fields).eq("student_id", sid).eq("id", record_id))


def save_day(sid, attendance, record_id=None):
    fields = attendance.model_dump(mode="json")
    # Serialize duplicate checks and writes in this single-process deployment.
    with attendance_lock:
        existing = (supabase.table("attendance").select("id").eq("student_id", sid)
                    .eq("date", fields["date"]).execute().data)
        if any(row["id"] != record_id for row in existing):
            raise HTTPException(409, "Attendance already exists for this date. Edit the existing entry.")
        return persist("attendance", sid, fields, record_id)


@router.post("/attendance", status_code=201)
def add_attendance(entry: Attendance, student=Depends(active_student)):
    return save_day(student["id"], entry)


@router.put("/attendance/{record_id}")
def edit_attendance(record_id: int, entry: Attendance, student=Depends(active_student)):
    return save_day(student["id"], entry, record_id)


@router.post("/marks", status_code=201)
def add_mark(entry: Mark, student=Depends(active_student)):
    fields = entry.model_dump(mode="json")
    fields["submission_date"] += "T00:00:00Z"
    return persist("marks", student["id"], fields, None)


@router.put("/marks/{record_id}")
def edit_mark(record_id: int, entry: Mark, student=Depends(active_student)):
    sid = student["id"]
    current = (supabase.table(TABLE["marks"]).select("submission_date").eq("student_id", sid)
               .eq("id", record_id).execute().data)
    if not current:
        raise HTTPException(404, "Mark not found.")
    fields = entry.model_dump(mode="json")
    stamp = current[0]["submission_date"] or ""
    if stamp[:10] == fields["submission_date"]:
        del fields["submission_date"]
    else:
        fields["submission_date"] += stamp[10:] or "T00:00:00Z"
    return persist("marks", sid, fields, record_id)


@router.delete("/{kind}/{record_id}")
def delete_entry(kind: Kind, record_id: int, student=Depends(active_student)):
    return write(supabase.table(TABLE[kind]).delete().eq("student_id", student["id"]).eq("id", record_id))

