"""Student dashboard and exam-discovery API calls."""

from urllib.parse import urlencode

from frontend.services.api import request

PAGE_SIZE = 100
PREFIX = "/api/v1/student"


async def get_dashboard():
    return normalize_dashboard(await request("GET", f"{PREFIX}/dashboard", auth=True))


async def list_activity(limit=20):
    rows = await request("GET", f"{PREFIX}/dashboard/activity?limit={limit}", auth=True)
    return [normalize_activity(row) for row in rows]


async def list_dashboard_upcoming(limit=10):
    rows = await request(
        "GET",
        f"{PREFIX}/dashboard/upcoming-exams?limit={limit}",
        auth=True,
    )
    return [normalize_exam(row) for row in rows]


async def list_exams(search="", availability=None):
    return await _list(f"{PREFIX}/exams", search=search, availability=availability)


async def list_upcoming(search=""):
    return await _list(f"{PREFIX}/exams/upcoming", search=search)


async def list_completed(search=""):
    return await _list(f"{PREFIX}/exams/completed", search=search)


async def get_exam(exam_id):
    raw = await request("GET", f"{PREFIX}/exams/{exam_id}", auth=True)
    return normalize_exam(raw)


async def _list(path, search="", availability=None):
    items, page = [], 1
    while True:
        params = {"page": page, "page_size": PAGE_SIZE}
        if search.strip():
            params["search"] = search.strip()
        if availability:
            params["availability"] = availability
        body = await request(
            "GET",
            f"{path}?{urlencode(params)}",
            auth=True,
        )
        batch = body["items"] if isinstance(body, dict) else body
        items.extend(batch)
        total = body.get("total") if isinstance(body, dict) else None
        if (
            len(batch) < PAGE_SIZE
            or (total is not None and len(items) >= total)
            or page >= 50
        ):
            break
        page += 1
    return [normalize_exam(row) for row in items]


def normalize_exam(raw):
    return {
        "id": raw.get("exam_id"),
        "title": raw.get("title") or "(untitled)",
        "description": raw.get("description") or "",
        "course": raw.get("course_name") or "",
        "teacher": raw.get("teacher_name") or "",
        "instructions": raw.get("instructions") or "",
        "marks": raw.get("total_marks") or 0,
        "minutes": raw.get("duration_minutes") or 0,
        "starts_at": raw.get("starts_at"),
        "ends_at": raw.get("ends_at"),
        "availability": raw.get("availability") or "",
        "attempts_left": raw.get("attempts_remaining"),
        "in_progress_id": raw.get("in_progress_attempt_id"),
        "attempt_id": raw.get("attempt_id"),
        "attempt_number": raw.get("attempt_number"),
        "attempt_status": raw.get("attempt_status") or "",
        "submitted_at": raw.get("submitted_at"),
    }


def normalize_activity(raw):
    return {
        "id": raw.get("id"),
        "action": raw.get("action") or "",
        "entity_type": raw.get("entity_type") or "",
        "summary": raw.get("summary") or raw.get("action") or "",
        "occurred_at": raw.get("occurred_at"),
    }


def normalize_dashboard(raw):
    return {
        "welcome": raw.get("welcome_message") or "",
        "available": raw.get("available_exam_count") or 0,
        "upcoming": raw.get("upcoming_exam_count") or 0,
        "active": raw.get("active_exam_count") or 0,
        "completed": raw.get("completed_exam_count") or 0,
        "pending": raw.get("pending_exam_count") or 0,
        "average": raw.get("average_score"),
        "results": [
            {
                "id": row.get("result_id"),
                "exam_id": row.get("exam_id"),
                "title": row.get("exam_title") or "Exam",
                "obtained": row.get("obtained_score"),
                "total": row.get("max_score"),
                "percentage": row.get("percentage"),
                "passed": row.get("passed"),
                "published_at": row.get("published_at"),
            }
            for row in raw.get("recent_results") or []
        ],
        "exams": [normalize_exam(row) for row in raw.get("available_exams") or []],
    }
