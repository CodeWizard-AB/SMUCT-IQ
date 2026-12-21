# exam_results_service.py: how students did in one exam (the teacher's monitoring and results screens).
#   GET   /api/v1/exams/{id}/attempts?status=&page=&page_size=  -> {"items": [...], "total", "page", "page_size"}
#   GET   /api/v1/exams/{id}/statistics                          -> participation numbers
#   GET   /api/v1/exams/{id}/results?page=&page_size=            -> {"items": [...], ...} one row per graded attempt
#   GET   /api/v1/exams/{id}/analytics                           -> class average, highest, lowest, per-question numbers
#   PATCH /api/v1/results/{result_id}   {"obtained_marks": N, "reason": "..."}  -> {"result": {...}, "adjustment": {...}}
# Field names were read from small /docs screenshots, so every one is read with a safe default.

from frontend.services.api import request

PAGE_SIZE = 100


async def _all(path):
    """Every row of a paginated list."""
    items, page = [], 1
    while True:
        body = await request("GET", f"{path}?page={page}&page_size={PAGE_SIZE}", auth=True)
        batch = body if isinstance(body, list) else (body.get("items") or [])
        items += batch
        total = body.get("total") if isinstance(body, dict) else None
        if len(batch) < PAGE_SIZE or (total and len(items) >= total) or page >= 50:
            break
        page += 1
    return items


async def list_attempts(exam_id):
    return [normalize_attempt(a) for a in await _all(f"/api/v1/exams/{exam_id}/attempts")]


async def list_results(exam_id):
    return [normalize_result(r) for r in await _all(f"/api/v1/exams/{exam_id}/results")]


async def get_statistics(exam_id):
    raw = await request("GET", f"/api/v1/exams/{exam_id}/statistics", auth=True)
    return {"enrolled": raw.get("total_enrolled_students") or 0, "attempted": raw.get("students_attempted") or 0,
            "completed": raw.get("students_completed") or 0,
            "participation": raw.get("participation_percentage") or 0,
            "completion": raw.get("completion_percentage") or 0,
            "attempts": raw.get("total_attempts") or 0, "in_progress": raw.get("in_progress_attempts") or 0,
            "submitted": raw.get("submitted_attempts") or 0, "timed_out": raw.get("timed_out_attempts") or 0}


async def get_analytics(exam_id):
    raw = await request("GET", f"/api/v1/exams/{exam_id}/analytics", auth=True)
    return {"results": raw.get("total_results") or 0, "completed": raw.get("completed_results") or 0,
            "pending": raw.get("pending_grading_results") or 0, "average": raw.get("class_average") or 0,
            "highest": raw.get("highest_score") or 0, "lowest": raw.get("lowest_score") or 0,
            "questions": [{"text": q.get("question_text") or "", "position": q.get("position") or 0,
                           "graded": q.get("attempts_graded") or 0, "correct": q.get("correct_answers") or 0,
                           "percent": q.get("score_percentage") or 0}
                          for q in raw.get("question_performance") or []]}


async def adjust_result(result_id, marks, reason):
    """Change the marks a student got. Returns the changed result."""
    body = await request("PATCH", f"/api/v1/results/{result_id}", auth=True,
                         data={"obtained_marks": marks, "reason": reason})
    return normalize_result(body.get("result") or body)


def number(value):
    """2.0 -> 2, so marks look clean."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value if value is not None else 0


def normalize_attempt(raw):
    return {"id": raw.get("attempt_id") or raw.get("id"), "student": raw.get("student_name") or "Student",
            "email": raw.get("student_email") or "", "number": raw.get("attempt_number") or 1,
            "status": str(raw.get("status") or "").lower(), "grading": str(raw.get("grading_status") or "").lower(),
            "started": raw.get("started_at"), "submitted": raw.get("submitted_at"),
            "seconds": raw.get("time_spent_seconds") or 0, "marks": number(raw.get("total_marks"))}


def normalize_result(raw):
    return {"id": raw.get("result_id") or raw.get("id"), "student": raw.get("student_name") or "Student",
            "email": raw.get("student_email") or "", "number": raw.get("attempt_number") or 1,
            "submitted": raw.get("submitted_at"), "total": number(raw.get("total_marks")),
            "obtained": number(raw.get("obtained_marks")), "percentage": raw.get("percentage") or 0,
            "passed": raw.get("passed"), "grading": str(raw.get("grading_status") or "").lower(),
            "publication": str(raw.get("publication_status") or "").lower()}