# question_service.py: the Question Bank endpoints.   GET /api/v1/questions  ->  the teacher's questions.
#
# The server sends questions in pages (page_size is at most 100), so list_questions() keeps asking until
# it has them all. normalize() uses the field names from the /docs page.

from frontend.services.api import request

PREFIX = "/api/v1/questions"
PAGE_SIZE = 100  # the most the server allows

TYPES = {"mcq": "MCQ", "multiple_choice": "MCQ", "true_false": "True/False", "truefalse": "True/False",
         "short_answer": "Short answer", "short": "Short answer"}


async def list_questions():
    """All of the teacher's questions (the server sends them in pages), ready for question_card()."""
    items, page = [], 1
    while True:
        body = await request("GET", f"{PREFIX}?page={page}&page_size={PAGE_SIZE}", auth=True)
        batch = body if isinstance(body, list) else (body.get("items") or body.get("questions") or body.get("data") or [])
        items += batch
        total = body.get("total") if isinstance(body, dict) else None
        if len(batch) < PAGE_SIZE or (total and len(items) >= total) or page >= 50:
            break
        page += 1
    return [normalize(raw) for raw in items]


async def get_question(question_id):
    return normalize(await request("GET", f"{PREFIX}/{question_id}", auth=True))


async def approve_question(question_id):
    """PATCH .../approve: turns an AI draft into an approved question. Returns the updated question."""
    return normalize(await request("PATCH", f"{PREFIX}/{question_id}/approve", auth=True))


async def archive_question(question_id):
    """PATCH .../archive: hides a question from use. Returns the updated question."""
    return normalize(await request("PATCH", f"{PREFIX}/{question_id}/archive", auth=True))


async def delete_question(question_id):
    await request("DELETE", f"{PREFIX}/{question_id}", auth=True)


async def bulk_delete_questions(question_ids):
    """POST .../bulk-delete with {"question_ids": [...]}. Returns the ids that were deleted."""
    body = await request("POST", f"{PREFIX}/bulk-delete", data={"question_ids": list(question_ids)}, auth=True)
    return body.get("deleted_ids", [])


def normalize(raw):
    """Turn one question from the server into the shape question_card() expects."""
    options = raw.get("options") or raw.get("choices") or []
    correct = raw.get("correct_answer", raw.get("answer", raw.get("correct_option")))
    if options and isinstance(options[0], dict):  # options like {"text": "...", "is_correct": true}
        texts = [o.get("text") or o.get("option_text") or o.get("label") or "" for o in options]
        for o, text in zip(options, texts):
            if o.get("is_correct"):
                correct = text
        options = texts

    kind = str(raw.get("question_type") or raw.get("type") or "").lower().replace("/", "_").replace(" ", "_").replace("-", "_")
    kind = TYPES.get(kind, "MCQ" if options else "Short answer")

    if kind == "True/False":
        options = options or ["True", "False"]
        if isinstance(correct, bool) or str(correct).lower() in ("true", "false"):
            correct = str(correct).capitalize()
    elif options and isinstance(correct, int) and 0 <= correct < len(options):  # the answer as a position
        correct = options[correct]
    elif options and isinstance(correct, str) and len(correct) == 1 and correct.upper() in "ABCDE"[:len(options)]:
        correct = options["ABCDE".index(correct.upper())]  # the answer as a letter

    topic = raw.get("topic") or raw.get("subject") or "General"
    if isinstance(topic, dict):  # a topic can arrive as {"id": 3, "name": "DBMS"}
        topic = topic.get("name") or topic.get("title") or "General"
    marks = raw.get("marks") or raw.get("mark") or raw.get("points") or 1
    if isinstance(marks, float) and marks.is_integer():  # 2.0 -> 2
        marks = int(marks)

    difficulty = str(raw.get("difficulty") or "medium").capitalize()
    return {"id": raw.get("id"),
            "text": raw.get("question_text") or raw.get("text") or raw.get("question") or "(no question text)",
            "type": kind, "options": options, "correct": "" if correct is None else str(correct),
            "explanation": raw.get("explanation") or "No explanation.",
            "difficulty": difficulty if difficulty in ("Easy", "Medium", "Hard") else "Medium",
            "topic": str(topic), "marks": marks,
            "status": str(raw.get("status") or "").lower(),      # for example "draft" for AI questions
            "job_id": raw.get("generation_job_id")}     
            
async def create_question(text, qtype, difficulty, explanation, topic, marks, level, language, options, correct):
    """Save a question the teacher wrote. Returns the saved question (it includes its status)."""
    kinds = {"MCQ": "mcq", "True/False": "true_false", "Short answer": "short_answer"}  # a guess, see /docs
    return await request("POST", "/api/v1/questions", auth=True, data={
        "question_text": text, "question_type": kinds.get(qtype, "mcq"), "difficulty": difficulty.lower(),
        "explanation": explanation, "topic": topic, "marks": marks, "educational_level": level,
        "language": language, "options": options, "correct_answer": correct})    
        
async def update_question(question_id, fields):
    """Save changes to a question. fields is a dict such as {"question_text": ..., "marks": 2}.
    Returns the saved question in the usual shape."""
    body = await request("PATCH", f"/api/v1/questions/{question_id}", auth=True, data=fields)
    return normalize(body)      # which AI job made it (None if typed by hand)