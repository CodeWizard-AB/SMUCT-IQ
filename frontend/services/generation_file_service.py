# generation_file_service.py: generate questions from an uploaded file.
#   POST /api/v1/generation/questions/file   (multipart/form-data)
#   file field: "files" (a list, we send one). Other fields: topic, instructions, question_count, question_type,
#   difficulty, educational_level, marks, language, mcq_options_count.
# The answer is a job, the same as the topic route, so generation_service.wait_for_job() works on it.

import asyncio
import mimetypes
from pathlib import Path

from frontend.services.api import request

URL = "/api/v1/generation/questions/file"
TYPES = {"MCQ": "mcq", "True/False": "true_false", "Short answer": "short_answer"}  # a guess: check in /docs


async def generate_from_file(path, topic="", text="", instructions="", count=10, qtype="MCQ", difficulty="Medium",
                             level="", marks=1, language="English", options=4):
    """Upload one file and start a generation job. Returns the job (a dict with an "id")."""
    file = Path(path)
    content = await asyncio.to_thread(file.read_bytes)
    mime = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    fields = {"topic": topic, "instructions": instructions, "question_count": count,
              "question_type": TYPES.get(qtype, "mcq"), "difficulty": difficulty.lower(),
              "educational_level": level, "marks": marks, "language": language, "mcq_options_count": options}
    form = {key: str(value) for key, value in fields.items() if value not in ("", None)}  # form values are text
    return await request("POST", URL, form=form, files=[("files", (file.name, content, mime))],
                         auth=True, timeout=120)