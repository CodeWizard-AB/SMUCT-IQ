# attempt_service.py: taking an exam, as a student.
#   POST /api/v1/exams/{exam_id}/attempts               start (the server snapshots the questions)
#   GET  /api/v1/attempts/{attempt_id}                  the attempt and its questions
#   PUT  /api/v1/attempts/{attempt_id}/answers/{question_id}   save or change one answer
#   POST /api/v1/attempts/{attempt_id}/submit           hand the exam in
#   GET  /api/v1/attempts/{attempt_id}/result           the marks and feedback
#
# We have not seen the real answers of these routes yet, so the field names below are best guesses and the
# code accepts several spellings. If something is off, the screens show what the server sent. Fix the names here.

from datetime import datetime, timezone

from frontend.services.api import ApiError, request

PREFIX = "/api/v1/attempts"


# ---------- the five requests ----------
async def start_attempt(exam_id, exam=None):
    """Start an attempt. Returns {"id", "seconds", "questions": [...]} ready for quiz_screen()."""
    raw = await request("POST", f"/api/v1/exams/{exam_id}/attempts", auth=True)
    raws = [raw]
    attempt = normalize_attempt(raws, exam or {})
    if not attempt["questions"] and attempt["id"]:  # the start answer may hold only the attempt, not the questions
        raws.append(await get_attempt(attempt["id"]))
        attempt = normalize_attempt(raws, exam or {})
    if not attempt["questions"]:
        seen = ", ".join(sorted(raw)) if isinstance(raw, dict) else str(type(raw))
        raise ApiError(f"The server did not send any questions. Fields it sent: {seen}")
    return attempt


async def get_attempt(attempt_id):
    return await request("GET", f"{PREFIX}/{attempt_id}", auth=True)


async def save_answer(attempt_id, question_id, option_id=None, text=None):
    """Save one answer. A multiple-choice answer is an option id, a written answer is text.
    The body field names are a guess: if the server answers 422, its message names the right ones."""
    body = {"selected_option_id": option_id} if option_id is not None else {"answer_text": text or ""}
    return await request("PUT", f"{PREFIX}/{attempt_id}/answers/{question_id}", data=body, auth=True)


async def submit_attempt(attempt_id):
    return await request("POST", f"{PREFIX}/{attempt_id}/submit", auth=True)


async def get_result(attempt_id):
    return normalize_result(await request("GET", f"{PREFIX}/{attempt_id}/result", auth=True))


# ---------- turning the server's answers into the shapes the screens use ----------
def _sources(raws):  # every dict that may hold a field: the answers themselves and any nested "attempt"
    found = []
    for raw in raws:
        if isinstance(raw, dict):
            found.append(raw)
            if isinstance(raw.get("attempt"), dict):
                found.append(raw["attempt"])
    return found


def _first(sources, *keys):
    for source in sources:
        for key in keys:
            if source.get(key) not in (None, ""):
                return source[key]
    return None


def _tidy(value):  # 2.0 -> 2, 72.456 -> 72.46
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    return int(value) if float(value).is_integer() else round(value, 2)


def normalize_attempt(raws, exam):
    sources = _sources(raws)
    questions = _first(sources, "questions", "attempt_questions") or []
    questions = sorted((normalize_question(q) for q in questions if isinstance(q, dict)),
                       key=lambda q: q["position"])

    minutes = _first(sources, "duration_minutes") or exam.get("minutes") or exam.get("duration_minutes") \
        or exam.get("duration")
    try:
        limit = int(float(minutes) * 60) if minutes else None
    except (TypeError, ValueError):
        limit = None
    seconds = limit
    deadline = _first(sources, "expires_at", "deadline", "deadline_at", "due_at", "ends_at")
    if deadline:  # the server's official deadline: the countdown is only a display of it
        try:
            end = datetime.fromisoformat(str(deadline).replace("Z", "+00:00"))
            if end.tzinfo is None:
                end = end.replace(tzinfo=timezone.utc)
            left = max(0, int((end - datetime.now(timezone.utc)).total_seconds()))
            seconds = left if limit is None else min(left, limit)  # "ends_at" might be the exam's end, not ours
        except ValueError:
            pass
    return {"id": _first(sources, "id", "attempt_id"), "seconds": seconds if seconds is not None else 3600,
            "questions": questions}


def normalize_question(raw):
    options = []
    for option in raw.get("options") or raw.get("choices") or []:
        if isinstance(option, dict):
            options.append({"id": option.get("id") or option.get("option_id"),
                            "text": option.get("option_text") or option.get("text") or option.get("label") or ""})
        else:
            options.append({"id": None, "text": str(option)})
    return {"id": raw.get("question_id") or raw.get("id"),
            "text": raw.get("question_text") or raw.get("text") or raw.get("question") or "(no question text)",
            "options": options, "marks": _tidy(raw.get("marks") or raw.get("mark") or 1),
            "position": raw.get("position") if isinstance(raw.get("position"), int) else 0}


def normalize_result(raw):
    """Marks and per-question feedback. 'raw' is kept so a screen can show it if the names do not match."""
    sources = _sources([raw])
    items = _first(sources, "answers", "questions", "items", "question_results") or []
    rows = []
    for item in items:
        if not isinstance(item, dict):
            continue
        chosen = item.get("selected_option") if isinstance(item.get("selected_option"), dict) else {}
        given = (item.get("selected_option_text") or item.get("answer_text") or item.get("selected_answer")
                 or chosen.get("option_text") or chosen.get("text") or item.get("answer") or "")
        awarded = item.get("marks_awarded", item.get("marks_obtained", item.get("obtained_marks")))
        rows.append({"text": item.get("question_text") or item.get("text") or "(question)",
                     "given": str(given), "correct": str(item.get("correct_answer") or ""),
                     "is_correct": item.get("is_correct"), "awarded": _tidy(awarded),
                     "marks": _tidy(item.get("marks") or item.get("max_marks") or 0),
                     "explanation": item.get("explanation") or ""})
    pending = sum(1 for row in rows if row["is_correct"] is None and row["awarded"] is None)
    return {"obtained": _tidy(_first(sources, "obtained_marks", "marks_obtained", "total_obtained_marks", "score")),
            "total": _tidy(_first(sources, "total_marks", "max_marks", "maximum_marks")),
            "percent": _tidy(_first(sources, "percentage", "percent")),
            "passed": _first(sources, "passed", "is_passed"),
            "rows": rows, "pending": pending, "raw": raw}