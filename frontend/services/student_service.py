# student_service.py: what a STUDENT sees. Log in as a student first (these routes refuse a teacher's token).
#   GET /api/v1/student/dashboard                  -> counts, recent_results, available_exams
#   GET /api/v1/student/exams?search=&availability=&page=&page_size=  -> {"items": [...], "total", ...}
#   GET /api/v1/student/exams/upcoming | /completed  (same ?search=&page=&page_size=) -> {"items": [...], ...}
#       completed exams also carry attempt_id, attempt_number, attempt_status, submitted_at
# Field names were read from the /docs examples (placeholders, not real data), so each is read with a default.

from frontend.services.api import request

PAGE_SIZE = 100  # the most the server allows


async def get_dashboard():
    return normalize_dashboard(await request("GET", "/api/v1/student/dashboard", auth=True))


async def list_exams():
    """All exams this student can see (the server sends them in pages)."""
    return await _list("/api/v1/student/exams")


async def list_upcoming():
    return await _list("/api/v1/student/exams/upcoming")


async def list_completed():
    """Exams the student has taken: one row per attempt, with attempt_id and submitted_at."""
    return await _list("/api/v1/student/exams/completed")


async def _list(path):
    items, page = [], 1
    while True:
        body = await request("GET", f"{path}?page={page}&page_size={PAGE_SIZE}", auth=True)
        batch = body if isinstance(body, list) else (body.get("items") or [])
        items += batch
        total = body.get("total") if isinstance(body, dict) else None
        if len(batch) < PAGE_SIZE or (total and len(items) >= total) or page >= 50:
            break
        page += 1
    return [normalize_exam(raw) for raw in items]


async def start_attempt(exam_id):
    """POST /api/v1/exams/{exam_id}/attempts: starts an attempt. Returns the server answer as it is (a dict)."""
    return await request("POST", f"/api/v1/exams/{exam_id}/attempts", data={}, auth=True)


def number(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value if value is not None else 0


def normalize_exam(raw):
    return {"id": raw.get("exam_id") or raw.get("id"), "title": raw.get("title") or "(untitled)",
            "description": raw.get("description") or "", "course": raw.get("course_name") or "",
            "teacher": raw.get("teacher_name") or "", "instructions": raw.get("instructions") or "",
            "marks": number(raw.get("total_marks")), "minutes": raw.get("duration_minutes") or 0,
            "starts_at": raw.get("starts_at"), "ends_at": raw.get("ends_at"),
            "availability": str(raw.get("availability") or "").lower(),
            "attempts_left": raw.get("attempts_remaining"),
            "in_progress_id": raw.get("in_progress_attempt_id"),
            "attempt_id": raw.get("attempt_id"), "attempt_number": raw.get("attempt_number"),
            "attempt_status": str(raw.get("attempt_status") or "").lower(),
            "submitted_at": raw.get("submitted_at")}


def normalize_result(raw):
    return {"id": raw.get("result_id") or raw.get("id"), "exam_id": raw.get("exam_id"),
            "title": raw.get("exam_title") or raw.get("title") or "Exam",
            "obtained": number(raw.get("obtained_marks")), "total": number(raw.get("total_marks") or raw.get("max_marks")),
            "percentage": raw.get("percentage") or 0, "passed": raw.get("passed"),
            "published_at": raw.get("published_at")}


def normalize_dashboard(raw):
    return {"welcome": raw.get("welcome_message") or "",
            "available": raw.get("available_exam_count") or 0, "upcoming": raw.get("upcoming_exam_count") or 0,
            "completed": raw.get("completed_exam_count") or 0, "average": raw.get("average_score") or 0,
            "results": [normalize_result(r) for r in raw.get("recent_results") or []],
            "exams": [normalize_exam(e) for e in raw.get("available_exams") or []]}