# exam_service.py: the teacher's Exams endpoints.
#   GET    /api/v1/exams                   -> {"items": [...], "total": N, "page": 1, "page_size": 20}
#   POST   /api/v1/exams                   -> create a draft exam (with its questions)
#   PATCH  /api/v1/exams/{id}              -> change title, times, ...
#   POST   /api/v1/exams/{id}/publish | close | archive | duplicate
#   DELETE /api/v1/exams/{id}              -> delete a draft exam
#   POST   /api/v1/exams/{id}/questions                  -> add a question  {question_id, marks, position}
#   PATCH  /api/v1/exams/{id}/questions/{question_id}    -> change its marks / position  {marks, position}
#   DELETE /api/v1/exams/{id}/questions/{question_id}    -> take it out of the exam
# Every exam answer has the same shape, so normalize() handles all of them.

from datetime import datetime, timezone
from urllib.parse import urlencode

from frontend.services.api import request

PREFIX = "/api/v1/exams"
PAGE_SIZE = 100  # the most the server allows


async def list_exams(search="", status=None, course_id=None):
    """All of the teacher's exams (the server sends them in pages)."""
    items, page = [], 1
    while True:
        params = {"page": page, "page_size": PAGE_SIZE}
        if search.strip():
            params["search"] = search.strip()
        if status:
            params["status"] = status
        if course_id:
            params["course_id"] = course_id
        body = await request(
            "GET",
            f"{PREFIX}?{urlencode(params)}",
            auth=True,
        )
        batch = body if isinstance(body, list) else (body.get("items") or [])
        items.extend(batch)
        total = body.get("total") if isinstance(body, dict) else None
        if (
            len(batch) < PAGE_SIZE
            or (total is not None and len(items) >= total)
            or page >= 50
        ):
            break
        page += 1
    return [normalize(raw) for raw in items]


async def get_exam(exam_id):
    return normalize(await request("GET", f"{PREFIX}/{exam_id}", auth=True))


async def create_exam(
    course_id,
    title,
    duration,
    questions,
    description="",
    instructions="",
    pass_mark=None,
    result_release_policy="after_close",
    show_correct_answers_after_release=False,
):
    """questions is a list of {"question_id": ..., "marks": ...}. Returns the new draft exam."""
    body = {
        "course_id": course_id,
        "title": title,
        "duration_minutes": duration,
        "description": description or None,
        "instructions": instructions or None,
        "pass_mark": pass_mark,
        "result_release_policy": result_release_policy,
        "show_correct_answers_after_release": show_correct_answers_after_release,
        "questions": questions,
    }
    return normalize(await request("POST", PREFIX, data=body, auth=True))


async def update_exam(exam_id, **fields):  # for example update_exam(id, starts_at="...", ends_at="...")
    return normalize(await request("PATCH", f"{PREFIX}/{exam_id}", data=fields, auth=True))


async def publish_exam(exam_id):
    return normalize(await request("POST", f"{PREFIX}/{exam_id}/publish", data={}, auth=True))


async def close_exam(exam_id):
    return normalize(await request("POST", f"{PREFIX}/{exam_id}/close", auth=True))


async def archive_exam(exam_id):
    return normalize(await request("POST", f"{PREFIX}/{exam_id}/archive", auth=True))


async def duplicate_exam(exam_id):
    return normalize(await request("POST", f"{PREFIX}/{exam_id}/duplicate", data={}, auth=True))


async def delete_exam(exam_id):
    await request("DELETE", f"{PREFIX}/{exam_id}", auth=True)


async def add_exam_question(exam_id, question_id, marks, position):  # answers with the whole exam
    body = {"question_id": question_id, "marks": marks, "position": position}
    return normalize(await request("POST", f"{PREFIX}/{exam_id}/questions", data=body, auth=True))


async def update_exam_question(exam_id, question_id, marks, position):
    body = {"marks": marks, "position": position}
    return normalize(await request("PATCH", f"{PREFIX}/{exam_id}/questions/{question_id}", data=body, auth=True))


async def remove_exam_question(exam_id, question_id):
    return normalize(await request("DELETE", f"{PREFIX}/{exam_id}/questions/{question_id}", auth=True))


def normalize(raw):
    """Turn one exam from the server into the shape the screens use."""
    marks = raw.get("total_marks") or 0
    if isinstance(marks, float) and marks.is_integer():
        marks = int(marks)
    return {"id": raw.get("id"),
            "course_id": raw.get("course_id"),
            "title": raw.get("title") or "(no title)",
            "description": raw.get("description") or "",
            "instructions": raw.get("instructions") or "",
            "duration": raw.get("duration_minutes") or 0,
            "status": str(raw.get("status") or "draft").capitalize(),  # Draft, Scheduled, Published, ...
            "starts_at": raw.get("starts_at"),
            "ends_at": raw.get("ends_at"),
            "pass_mark": raw.get("pass_mark"),
            "result_release_policy": raw.get("result_release_policy") or "after_close",
            "show_correct_answers_after_release": raw.get("show_correct_answers_after_release", False),
            "total_marks": marks,
            "question_count": len(raw.get("questions") or []),
            "questions": sorted((normalize_question(q) for q in raw.get("questions") or []),
                                key=lambda q: q["position"])}


def normalize_question(raw):
    """One question inside an exam."""
    marks = raw.get("marks") or 0
    if isinstance(marks, float) and marks.is_integer():
        marks = int(marks)
    return {"id": raw.get("question_id"), "text": raw.get("question_text") or "",
            "type": raw.get("question_type") or "", "marks": marks, "position": raw.get("position") or 0}


def local_time(value):
    """'2026-12-25T04:00:00Z' -> '25 Dec 2026, 10:00' in the computer's own time zone."""
    if not value:
        return ""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone().strftime("%d %b %Y, %H:%M")
    except ValueError:
        return str(value)[:16].replace("T", " ")


def to_utc(text):
    """'2026-12-25 10:00' (typed in local time) -> the UTC text the server wants. '' -> None.
    Raises ValueError if the text is not in that format."""
    text = text.strip()
    if not text:
        return None
    local = datetime.strptime(text, "%Y-%m-%d %H:%M")
    return local.astimezone(timezone.utc).isoformat()