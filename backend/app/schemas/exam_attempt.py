# Import response timestamps and identifiers.
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


# Accept a selected option, written response, or explicit answer clearing.
class SaveAttemptAnswerRequest(BaseModel):
    selected_option_id: UUID | None = None
    answer_text: str | None = Field(default=None, max_length=10000)

    @model_validator(mode="after")
    def reject_multiple_answer_forms(self):
        if self.selected_option_id is not None and self.answer_text is not None:
            raise ValueError(
                "Provide either selected_option_id or answer_text, not both."
            )
        return self


# Expose a safe option snapshot without its answer key.
class AttemptOptionRead(BaseModel):
    id: UUID
    position: int
    option_text: str


# Show one attempt question and the student's current answer state.
class AttemptQuestionRead(BaseModel):
    question_id: UUID
    position: int
    question_text: str
    question_type: Literal["mcq", "true_false", "short_answer"]
    marks: int
    options: list[AttemptOptionRead]
    answered: bool
    selected_option_id: UUID | None
    answer_text: str | None
    answered_at: datetime | None


# Return one attempt answer without grading or correct-answer data.
class AttemptAnswerRead(BaseModel):
    question_id: UUID
    answered: bool
    selected_option_id: UUID | None
    answer_text: str | None
    answered_at: datetime | None


# Return attempt instructions, question snapshots, and server time remaining.
class ExamAttemptRead(BaseModel):
    id: UUID
    exam_id: UUID
    exam_title: str
    instructions: str | None
    status: str
    started_at: datetime
    expires_at: datetime
    submitted_at: datetime | None
    remaining_seconds: int
    max_score: int
    questions: list[AttemptQuestionRead]
