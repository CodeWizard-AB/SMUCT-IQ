# generation_service.py: the AI generation endpoints.
#   POST /api/v1/generation/questions     -> starts a generation job
#   GET  /api/v1/generation/jobs/{id}     -> the job (status, generated_count, error_message)
# The generated questions are saved to the question bank as drafts by the server.

import asyncio

from frontend.services.api import ApiError, request

PREFIX = "/api/v1/generation"

# what the screen shows -> what the server expects
TYPES = {"MCQ": "mcq", "True/False": "true_false", "Short answer": "short_answer"}
INPUT_TYPES = {"topic": "topic", "text": "text", "existing": "existing"}

# job status words (our best guess; compare with a real response from /docs if a job never finishes)
DONE = {"completed", "complete", "done", "success", "succeeded", "finished"}
FAILED = {"failed", "error", "cancelled", "canceled"}


async def generate(method, topic="", text="", instructions="", count=10, qtype="MCQ", difficulty="Medium",
                   level="University", marks=1, language="English", options=4):
    """Start a generation job. Returns the job (a dict). Raises ApiError with a readable message."""
    body = {"input_type": INPUT_TYPES[method], "topic": topic, "source_text": text, "instructions": instructions,
            "question_count": count, "question_type": TYPES.get(qtype, "mcq"), "difficulty": difficulty.lower(),
            "educational_level": level, "marks": marks, "language": language, "mcq_options_count": options}
    body = {key: value for key, value in body.items() if value != ""}  # leave out what was not filled in
    # the AI can take a while, so wait up to two minutes for the answer
    return await request("POST", f"{PREFIX}/questions", data=body, auth=True, timeout=120)


async def get_job(job_id):
    return await request("GET", f"{PREFIX}/jobs/{job_id}", auth=True)


async def list_jobs():
    return await request("GET", f"{PREFIX}/jobs", auth=True)


async def wait_for_job(job, on_status=None, tries=60, delay=2):
    """Check the job every `delay` seconds until it is finished. Returns the finished job."""
    for _ in range(tries):
        state = str(job.get("status") or "").lower()
        if state in FAILED:
            raise ApiError(job.get("error_message") or "The AI could not generate the questions.")
        if state in DONE or job.get("completed_at"):
            return job
        if on_status:
            on_status(state)
        await asyncio.sleep(delay)
        job = await get_job(job["id"])
    raise ApiError("Generating is taking too long. Check your question bank in a minute.")