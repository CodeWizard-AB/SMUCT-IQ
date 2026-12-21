# dashboard_service.py: the teacher dashboard endpoint.
#   GET /api/v1/teacher/dashboard  ->  counts, recent_activity, upcoming_exams and quick_actions in ONE answer
#   (GET .../activity and .../upcoming-exams take ?limit= and return the same lists on their own.)

from datetime import datetime

from frontend.services.api import request

PREFIX = "/api/v1/teacher/dashboard"


async def get_dashboard():
    """Everything the teacher Overview screen needs, in one request."""
    return normalize(await request("GET", PREFIX, auth=True))


async def list_activity(limit=20):
    body = await request("GET", f"{PREFIX}/activity?limit={limit}", auth=True)
    return [normalize_activity(a) for a in (body if isinstance(body, list) else [])]


async def list_upcoming(limit=10):
    body = await request("GET", f"{PREFIX}/upcoming-exams?limit={limit}", auth=True)
    return [normalize_upcoming(e) for e in (body if isinstance(body, list) else [])]


def when(value):
    """'2026-12-25T10:00:00Z' -> '25 Dec, 10:00' in the computer's time zone."""
    if not value:
        return ""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone().strftime("%d %b, %H:%M")
    except ValueError:
        return str(value)


def normalize_activity(raw):
    return {"id": raw.get("id"), "who": raw.get("actor_name") or "Someone",
            "action": raw.get("action") or "", "kind": raw.get("entity_type") or "",
            "summary": raw.get("summary") or raw.get("action") or "", "time": when(raw.get("occurred_at"))}


def normalize_upcoming(raw):
    return {"id": raw.get("exam_id"), "title": raw.get("title") or "(untitled)",
            "course": raw.get("course_name") or "", "opens": when(raw.get("starts_at")),
            "closes": when(raw.get("ends_at")), "minutes": raw.get("duration_minutes") or 0,
            "status": str(raw.get("status") or "scheduled").capitalize(),
            "questions": raw.get("question_count") or 0, "marks": raw.get("total_marks") or 0}


def normalize(raw):
    return {"questions": raw.get("total_questions") or 0, "exams": raw.get("total_exams") or 0,
            "published": raw.get("published_exam_count") or 0, "drafts": raw.get("draft_exam_count") or 0,
            "attempts": raw.get("total_student_attempts") or 0,
            "average": raw.get("average_student_score"),
            "activity": [normalize_activity(a) for a in raw.get("recent_activity") or []],
            "upcoming": [normalize_upcoming(e) for e in raw.get("upcoming_exams") or []],
            "quick_actions": raw.get("quick_actions") or []}