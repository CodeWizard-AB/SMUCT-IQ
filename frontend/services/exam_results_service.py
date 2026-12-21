"""Teacher monitoring, analytics, result, export, and adjustment API calls."""

from urllib.parse import urlencode

from frontend.services.api import request, request_text

PAGE_SIZE = 100
EXAMS = "/api/v1/exams"


async def _all(path, filters=None):
    items, page = [], 1
    while True:
        params = {"page": page, "page_size": PAGE_SIZE}
        params.update(filters or {})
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
            return items
        page += 1


async def list_attempts(exam_id, status=None):
    filters = {"status": status} if status else None
    return [
        normalize_attempt(row)
        for row in await _all(f"{EXAMS}/{exam_id}/attempts", filters)
    ]


async def get_attempt_details(exam_id, attempt_id):
    raw = await request(
        "GET",
        f"{EXAMS}/{exam_id}/attempts/{attempt_id}",
        auth=True,
    )
    return {
        **normalize_attempt(raw),
        "questions": [
            {
                "text": question.get("question_text") or "",
                "position": question.get("position") or 0,
                "topic": question.get("topic") or "",
                "marks": question.get("marks") or 0,
                "student_answer": question.get("selected_option_text")
                or question.get("answer_text")
                or "",
                "correct_answer": question.get("correct_answer") or "",
                "awarded_marks": question.get("awarded_marks"),
                "is_correct": question.get("is_correct"),
                "grading_status": question.get("grading_status") or "",
                "feedback": question.get("feedback") or "",
                "explanation": question.get("explanation") or "",
                "options": question.get("options") or [],
            }
            for question in raw.get("questions") or []
        ],
    }


async def list_participants(exam_id):
    return [
        normalize_participant(row)
        for row in await _all(f"{EXAMS}/{exam_id}/participants")
    ]


async def list_results(exam_id):
    return [
        normalize_result(row)
        for row in await _all(f"{EXAMS}/{exam_id}/results")
    ]


async def get_student_results(exam_id, student_id):
    raw = await request(
        "GET",
        f"{EXAMS}/{exam_id}/results/{student_id}",
        auth=True,
    )
    return {
        "student_id": raw.get("student_id"),
        "student": raw.get("student_name") or "Student",
        "email": raw.get("student_email") or "",
        "results": [normalize_result(row) for row in raw.get("results") or []],
    }


async def export_results_csv(exam_id):
    return await request_text(
        "GET",
        f"{EXAMS}/{exam_id}/results/export",
        auth=True,
    )


async def get_statistics(exam_id):
    raw = await request("GET", f"{EXAMS}/{exam_id}/statistics", auth=True)
    return {
        "enrolled": raw.get("total_enrolled_students") or 0,
        "attempted": raw.get("students_attempted") or 0,
        "not_attempted": raw.get("students_not_attempted") or 0,
        "completed": raw.get("students_completed") or 0,
        "participation": raw.get("participation_percentage") or 0,
        "completion": raw.get("completion_percentage") or 0,
        "attempts": raw.get("total_attempts") or 0,
        "in_progress": raw.get("in_progress_attempts") or 0,
        "submitted": raw.get("submitted_attempts") or 0,
        "timed_out": raw.get("timed_out_attempts") or 0,
        "completed_attempts": raw.get("completed_attempts") or 0,
    }


async def get_analytics(exam_id):
    raw = await request("GET", f"{EXAMS}/{exam_id}/analytics", auth=True)
    return {
        "results": raw.get("total_results") or 0,
        "completed": raw.get("completed_results") or 0,
        "pending": raw.get("pending_grading_results") or 0,
        "average": raw.get("class_average"),
        "highest": raw.get("highest_score"),
        "lowest": raw.get("lowest_score"),
        "questions": [
            {
                "text": question.get("question_text") or "",
                "position": question.get("position") or 0,
                "graded": question.get("attempts_graded") or 0,
                "correct": question.get("correct_answers") or 0,
                "percent": question.get("score_percentage"),
            }
            for question in raw.get("question_performance") or []
        ],
    }


async def adjust_result(result_id, marks, reason):
    body = await request(
        "PATCH",
        f"/api/v1/results/{result_id}",
        auth=True,
        data={"obtained_marks": marks, "reason": reason},
    )
    return normalize_result(body.get("result") or body)


def number(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value if value is not None else 0


def normalize_attempt(raw):
    return {
        "id": raw.get("attempt_id") or raw.get("id"),
        "student_id": raw.get("student_id"),
        "student": raw.get("student_name") or "Student",
        "email": raw.get("student_email") or "",
        "number": raw.get("attempt_number") or 1,
        "status": str(raw.get("status") or "").lower(),
        "grading": str(raw.get("grading_status") or "").lower(),
        "started": raw.get("started_at"),
        "submitted": raw.get("submitted_at"),
        "seconds": raw.get("time_spent_seconds") or 0,
        "marks": number(raw.get("total_marks")),
    }


def normalize_participant(raw):
    return {
        "student_id": raw.get("student_id"),
        "student": raw.get("student_name") or "Student",
        "email": raw.get("student_email") or "",
        "enrollment": raw.get("enrollment_status") or "",
        "has_attempted": raw.get("has_attempted", False),
        "attempt_count": raw.get("attempt_count") or 0,
        "latest_attempt_id": raw.get("latest_attempt_id"),
        "latest_status": raw.get("latest_attempt_status") or "",
        "latest_started": raw.get("latest_attempt_started_at"),
        "latest_submitted": raw.get("latest_submission_at"),
    }


def normalize_result(raw):
    return {
        "id": raw.get("result_id") or raw.get("id"),
        "attempt_id": raw.get("attempt_id"),
        "student_id": raw.get("student_id"),
        "student": raw.get("student_name") or "Student",
        "email": raw.get("student_email") or "",
        "number": raw.get("attempt_number") or 1,
        "submitted": raw.get("submitted_at"),
        "total": number(raw.get("total_marks")),
        "obtained": number(raw.get("obtained_marks")),
        "percentage": raw.get("percentage"),
        "passed": raw.get("passed"),
        "grading": str(raw.get("grading_status") or "").lower(),
        "publication": str(raw.get("publication_status") or "").lower(),
    }
