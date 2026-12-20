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


# Validate timezone-aware schedule values on exam request schemas.
def _validate_schedule_window(
    starts_at: datetime | None,
    ends_at: datetime | None,
) -> None:
    for field_name, value in (("starts_at", starts_at), ("ends_at", ends_at)):
        if value is not None and value.utcoffset() is None:
            raise ValueError(f"{field_name} must include a timezone.")
    if starts_at is not None and ends_at is not None and ends_at <= starts_at:
        raise ValueError("ends_at must be later than starts_at.")


# Describe one question and its exam-specific marks.
class ExamQuestionCreate(BaseModel):
    question_id: UUID
    marks: int | None = Field(default=None, ge=1, le=100)


# Describe a question being added to a draft exam.
class ExamQuestionAdd(ExamQuestionCreate):
    position: int | None = Field(default=None, ge=1)


# Describe marks or position changes to an assigned question.
class ExamQuestionUpdate(BaseModel):
    marks: int | None = Field(default=None, ge=1, le=100)
    position: int | None = Field(default=None, ge=1, le=200)

    @model_validator(mode="after")
    def require_update_values(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Provide marks, position, or both.")
        if "marks" in self.model_fields_set and self.marks is None:
            raise ValueError("Question marks cannot be null.")
        if "position" in self.model_fields_set and self.position is None:
            raise ValueError("Question position cannot be null.")
        return self


# Allow an optional custom title when duplicating an exam.
class ExamDuplicateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Exam title cannot be blank.")
        return normalized


# Validate the fields required to create a draft exam.
class ExamCreate(BaseModel):
    course_id: UUID
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    duration_minutes: int = Field(ge=1, le=600)
    instructions: str | None = Field(default=None, max_length=10000)
    pass_mark: int | None = Field(
        default=None,
        ge=0,
        description="Passing score in marks; omit to disable pass/fail.",
    )
    result_release_policy: Literal["after_close", "immediate"] = Field(
        default="after_close",
        description="Release graded results only after close, or immediately.",
    )
    show_correct_answers_after_release: bool = Field(
        default=False,
        description="Allow answer review only after the result is released.",
    )
    starts_at: datetime | None = None
    ends_at: datetime | None = None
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
        _validate_schedule_window(self.starts_at, self.ends_at)
        return self


# Validate editable exam fields while the exam is still a draft.
class ExamUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    instructions: str | None = Field(default=None, max_length=10000)
    pass_mark: int | None = Field(
        default=None,
        ge=0,
        description="Passing score in marks; null disables pass/fail.",
    )
    result_release_policy: Literal["after_close", "immediate"] | None = Field(
        default=None,
        description="Release graded results only after close, or immediately.",
    )
    show_correct_answers_after_release: bool | None = Field(
        default=None,
        description="Allow answer review only after the result is released.",
    )
    starts_at: datetime | None = None
    ends_at: datetime | None = None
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
        if (
            "result_release_policy" in self.model_fields_set
            and self.result_release_policy is None
        ):
            raise ValueError("Result release policy cannot be null.")
        if (
            "show_correct_answers_after_release" in self.model_fields_set
            and self.show_correct_answers_after_release is None
        ):
            raise ValueError("Answer release setting cannot be null.")
        if self.questions is not None:
            question_ids = [item.question_id for item in self.questions]
            if len(question_ids) != len(set(question_ids)):
                raise ValueError("An exam cannot contain a question more than once.")
        _validate_schedule_window(self.starts_at, self.ends_at)
        return self


# Validate an optional scheduling window for publication.
class PublishExamRequest(BaseModel):
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    @model_validator(mode="after")
    def validate_schedule(self) -> Self:
        _validate_schedule_window(self.starts_at, self.ends_at)
        return self


# Return one answer option while previewing an exam.
class ExamQuestionOptionRead(BaseModel):
    id: UUID
    position: int
    option_text: str
    is_correct: bool


# Return an exam question with its source text and assigned marks.
class ExamQuestionRead(BaseModel):
    question_id: UUID
    question_text: str
    question_type: str
    position: int
    marks: int
    explanation: str | None
    correct_answer: str | None
    options: list[ExamQuestionOptionRead] = Field(default_factory=list)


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
    pass_mark: int | None
    result_release_policy: Literal["after_close", "immediate"]
    show_correct_answers_after_release: bool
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
