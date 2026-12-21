"""Student exam-attempt and released-result API calls."""

from frontend.services.api import ApiError, request

ATTEMPTS = "/api/v1/attempts"


async def start_attempt(exam_id):
    """Start or resume an attempt, then refresh its server-owned state."""
    started = await request(
        "POST",
        f"/api/v1/exams/{exam_id}/attempts",
        auth=True,
    )
    attempt_id = started.get("id") if isinstance(started, dict) else None
    if not attempt_id:
        raise ApiError("The server did not return an attempt ID.")

    attempt = await get_attempt(attempt_id)
    answers = await get_answers(attempt_id)
    normalized = normalize_attempt(attempt, answers)
    if not normalized["questions"]:
        raise ApiError("The server did not include any questions in this attempt.")
    return normalized


async def get_attempt(attempt_id):
    return await request("GET", f"{ATTEMPTS}/{attempt_id}", auth=True)


async def get_answers(attempt_id):
    return await request("GET", f"{ATTEMPTS}/{attempt_id}/answers", auth=True)


async def save_answer(attempt_id, question_id, option_id=None, text=None):
    body = (
        {"selected_option_id": option_id}
        if option_id is not None
        else {"answer_text": text or ""}
    )
    return await request(
        "PUT",
        f"{ATTEMPTS}/{attempt_id}/answers/{question_id}",
        data=body,
        auth=True,
    )


async def submit_attempt(attempt_id):
    return await request("POST", f"{ATTEMPTS}/{attempt_id}/submit", auth=True)


async def get_result(attempt_id):
    raw = await request(
        "GET",
        f"{ATTEMPTS}/{attempt_id}/result",
        auth=True,
    )
    return normalize_result(raw)


async def get_result_by_id(result_id):
    raw = await request(
        "GET",
        f"/api/v1/student/results/{result_id}",
        auth=True,
    )
    return normalize_result(raw)


def normalize_attempt(raw, answer_rows):
    """Convert the attempt API response into the quiz screen's view model."""
    answers = {
        row["question_id"]: row
        for row in answer_rows
        if isinstance(row, dict) and row.get("question_id")
    }
    questions = []
    for raw_question in raw.get("questions") or []:
        question = normalize_question(raw_question)
        answer = answers.get(question["id"], {})
        question["selected_option_id"] = (
            answer.get("selected_option_id")
            or raw_question.get("selected_option_id")
        )
        question["answer_text"] = (
            answer.get("answer_text")
            if answer.get("answer_text") is not None
            else raw_question.get("answer_text")
        )
        questions.append(question)
    return {
        "id": raw.get("id"),
        "seconds": max(0, int(raw.get("remaining_seconds") or 0)),
        "questions": questions,
    }


def normalize_question(raw):
    options = [
        {
            "id": option.get("id"),
            "text": option.get("option_text") or "",
        }
        for option in raw.get("options") or []
    ]
    return {
        "id": raw.get("question_id"),
        "text": raw.get("question_text") or "",
        "options": options,
        "marks": raw.get("marks") or 0,
        "position": raw.get("position") or 0,
        "selected_option_id": raw.get("selected_option_id"),
        "answer_text": raw.get("answer_text") or "",
    }


def normalize_result(raw):
    rows = []
    for item in raw.get("questions") or []:
        rows.append(
            {
                "text": item.get("question_text") or "",
                "given": item.get("student_answer") or "",
                "correct": item.get("correct_answer") or "",
                "is_correct": item.get("is_correct"),
                "awarded": item.get("awarded_marks"),
                "marks": item.get("marks") or 0,
                "explanation": item.get("explanation") or "",
                "options": item.get("options") or [],
            }
        )
    return {
        "id": raw.get("result_id"),
        "attempt_id": raw.get("attempt_id"),
        "obtained": raw.get("obtained_marks"),
        "total": raw.get("total_marks"),
        "percent": raw.get("percentage"),
        "passed": raw.get("passed"),
        "grading_status": raw.get("grading_status"),
        "publication_status": raw.get("publication_status"),
        "answer_review_available": raw.get("answer_review_available", False),
        "rows": rows,
        "pending": (
            raw.get("grading_status") != "complete"
            or raw.get("publication_status") != "published"
        ),
    }
