# Import datetime and UUID types used by the exam API.
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

# Import Pydantic models and validation helpers.
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


# Describe one question and its exam-specific marks.
class ExamQuestionCreate(BaseModel):
    question_id: UUID
    marks: int | None = Field(default=None, ge=1, le=100)


# Validate the fields required to create a draft exam.
class ExamCreate(BaseModel):
    course_id: UUID
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    duration_minutes: int = Field(ge=1, le=600)
    instructions: str | None = Field(default=None, max_length=10000)
    questions: list[ExamQuestionCreate] = Field(default_factory=list, max_length=200)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Exam title cannot be blank.")
        return normalized

    @model_validator(mode="after")
    def require_unique_questions(self) -> Self:
        question_ids = [item.question_id for item in self.questions]
        if len(question_ids) != len(set(question_ids)):
            raise ValueError("An exam cannot contain a question more than once.")
        return self


# Validate editable exam fields while the exam is still a draft.
class ExamUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    instructions: str | None = Field(default=None, max_length=10000)
    questions: list[ExamQuestionCreate] | None = Field(default=None, max_length=200)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Exam title cannot be blank.")
        return normalized

    @model_validator(mode="after")
    def validate_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one exam field must be provided.")
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("Exam title cannot be null.")
        if "duration_minutes" in self.model_fields_set and self.duration_minutes is None:
            raise ValueError("Exam duration cannot be null.")
        if self.questions is not None:
            question_ids = [item.question_id for item in self.questions]
            if len(question_ids) != len(set(question_ids)):
                raise ValueError("An exam cannot contain a question more than once.")
        return self


# Validate an optional scheduling window for publication.
class PublishExamRequest(BaseModel):
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    @model_validator(mode="after")
    def validate_schedule(self) -> Self:
        for field_name in ("starts_at", "ends_at"):
            value = getattr(self, field_name)
            if value is not None and value.utcoffset() is None:
                raise ValueError(f"{field_name} must include a timezone.")
        if (
            self.starts_at is not None
            and self.ends_at is not None
            and self.ends_at <= self.starts_at
        ):
            raise ValueError("ends_at must be later than starts_at.")
        return self


# Return an exam question with its source text and assigned marks.
class ExamQuestionRead(BaseModel):
    question_id: UUID
    question_text: str
    question_type: str
    position: int
    marks: int


# Return the complete exam and its configured question list.
class ExamRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    teacher_id: UUID
    course_id: UUID
    title: str
    description: str | None
    duration_minutes: int
    instructions: str | None
    status: Literal["draft", "scheduled", "published", "closed", "archived"]
    starts_at: datetime | None
    ends_at: datetime | None
    published_at: datetime | None
    closed_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    total_marks: int
    questions: list[ExamQuestionRead] = Field(default_factory=list)


# Return a paginated list of teacher-owned exams.
class ExamListRead(BaseModel):
    items: list[ExamRead]
    total: int
    page: int
    page_size: int
