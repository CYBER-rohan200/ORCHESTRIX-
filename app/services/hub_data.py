"""Read-through academic data. No cached student snapshots or external model calls."""
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict
from statistics import mean

from db import supabase


def pages(table, fields, sid=None):
    offset = 0
    while True:
        query = supabase.table(table).select(fields).order("id")
        if table == "users":
            query = query.eq("role","student").eq("is_active", True)
        if sid is not None:
            query = query.eq("id" if table == "users" else "student_id", sid)
        rows = query.range(offset, offset+499).execute().data
        yield from rows
        if len(rows) < 500:
            break
        offset += len(rows)


def load(sid=None):
    roster = {u["id"]: dict(u, days=[], results=[]) for u in
              pages("users","id,username,school_id,user_profiles(full_name)",sid)}
    for table, fields, key in [
        ("attendance","student_id,date,status","days"),
        ("assignment_submission","student_id,submission_date,subject,marks","results")
    ]:
        for row in pages(table,fields,sid):
            if row["student_id"] in roster:
                roster[row["student_id"]][key].append(row)
    for student in roster.values():
        profile = student.pop("user_profiles") or {}
        if isinstance(profile,list):
            profile = profile[0]
        student["name"] = profile.get("full_name") or student["username"]
        student["days"].sort(key=lambda d:d["date"])
        student["results"].sort(key=lambda r:r["submission_date"] or "")
    return roster


def summarize(student, start="", end="9999-12-31", subject=""):
    days = [d for d in student["days"] if start <= d["date"] <= end]
    results = [r for r in student["results"] if r["marks"] is not None
               and start <= (r["submission_date"] or "")[:10] <= end
               and (not subject or subject.casefold() == (r["subject"] or "").casefold())]
    groups = defaultdict(list)
    for r in results:
        groups[r["subject"] or "Unspecified"].append(r["marks"])
    counts = {code.lower(): sum(d["status"] == code for d in days) for code in ("PRESENT","LATE","ABSENT")}
    return dict(**counts, days=days, results=results,
                attendance=100*(counts["present"]+counts["late"])/len(days) if days else None,
                marks=mean(r["marks"] for r in results) if results else None,
                subjects={k:mean(v) for k,v in groups.items()})


def tenth(value):
    return float(Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def percent(value):
    return "No records" if value is None else f"{tenth(value):.1f}%"


def warnings(s):
    issues = []
    for key, threshold in [("attendance",75),("marks",40)]:
        if s[key] is not None and s[key] < threshold:
            issues.append(f"{key.title()} is {percent(s[key])}, below {threshold}%.")
    return issues


def describe(s):
    return (f"Attendance: {percent(s['attendance'])} • {s['present']} present, {s['late']} late, "
            f"{s['absent']} absent ({len(s['days'])} days). Late counts as attended.\n"
            f"Average marks: {percent(s['marks'])} across {len(s['results'])} assessments.")

