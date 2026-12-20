# Import datetime values for timestamps in API responses.
from datetime import datetime

# Import Literal to restrict supported question values.
from typing import Literal
from uuid import UUID

# Import Pydantic models and validation tools.
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# Describe one answer option submitted by a teacher.
class QuestionOptionCreate(BaseModel):

    # Store the answer text.
    option_text: str = Field(min_length=1, max_length=5000)

    # Mark whether this option is correct.
    is_correct: bool = False

    # Reject whitespace-only option text.
    @field_validator("option_text")
    @classmethod
    def validate_option_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Option text cannot be empty.")
        return value


# Describe one complete manual question creation request.
class QuestionCreate(BaseModel):

    # Store the question text.
    question_text: str = Field(min_length=1)

    # Restrict supported question types.
    question_type: Literal["mcq", "true_false", "short_answer"]

    # Restrict supported difficulty levels.
    difficulty: Literal["easy", "medium", "hard"] = "medium"

    # Store an optional explanation.
    explanation: str | None = Field(default=None, max_length=10000)

    # Store an optional topic.
    topic: str | None = Field(default=None, max_length=255)

    # Store marks for this question.
    marks: int = Field(default=1, ge=1, le=100)

    # Store an optional educational level.
    educational_level: str | None = Field(default=None, max_length=100)

    # Store the question language.
    language: str = Field(default="English", max_length=50)

    # Store options for MCQ or true/false questions.
    options: list[QuestionOptionCreate] = Field(default_factory=list)

    # Store the direct correct answer for short-answer questions.
    correct_answer: str | None = Field(default=None, max_length=10000)

    # Reject whitespace-only question text.
    @field_validator("question_text")
    @classmethod
    def validate_question_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question text cannot be empty.")
        return value

    # Apply question-type-specific validation.
    @model_validator(mode="after")
    def validate_question_type(self):
        if self.question_type == "mcq":
            if len(self.options) < 2 or len(self.options) > 10:
                raise ValueError("An MCQ must contain between 2 and 10 options.")
            if sum(option.is_correct for option in self.options) != 1:
                raise ValueError("An MCQ must contain exactly one correct option.")
        elif self.question_type == "true_false":
            if len(self.options) != 2:
                raise ValueError("A true/false question must contain exactly two options.")
            if sum(option.is_correct for option in self.options) != 1:
                raise ValueError("A true/false question must contain exactly one correct option.")
            normalized = {option.option_text.strip().lower() for option in self.options}
            if normalized != {"true", "false"}:
                raise ValueError("True/false options must be 'True' and 'False'.")
        else:
            if not self.correct_answer or not self.correct_answer.strip():
                raise ValueError("A short-answer question requires a correct answer.")
            if self.options:
                raise ValueError("A short-answer question cannot contain options.")
        return self


# Describe fields that may be changed for an existing question.
class QuestionUpdate(BaseModel):

    # Allow question text updates.
    question_text: str | None = Field(default=None, min_length=1)

    # Allow difficulty updates.
    difficulty: Literal["easy", "medium", "hard"] | None = None

    # Allow explanation updates.
    explanation: str | None = Field(default=None, max_length=10000)

    # Allow topic updates.
    topic: str | None = Field(default=None, max_length=255)

    # Allow marks updates.
    marks: int | None = Field(default=None, ge=1, le=100)

    # Allow educational-level updates.
    educational_level: str | None = Field(default=None, max_length=100)

    # Allow language updates.
    language: str | None = Field(default=None, max_length=50)

    # Allow status updates.
    status: Literal["draft", "published", "archived"] | None = None

    # Allow options to be replaced.
    options: list[QuestionOptionCreate] | None = None

    # Allow short-answer correct-answer updates.
    correct_answer: str | None = None


# Select a bounded set of questions for an atomic bulk deletion.
class BulkQuestionDeleteRequest(BaseModel):
    question_ids: list[UUID] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def require_unique_question_ids(self):
        if len(self.question_ids) != len(set(self.question_ids)):
            raise ValueError("Question IDs must not contain duplicates.")
        return self


# Return the question IDs removed by a bulk-delete operation.
class BulkQuestionDeleteRead(BaseModel):
    deleted_count: int
    deleted_ids: list[UUID]


# Describe one option in API responses.
class QuestionOptionRead(BaseModel):

    # Enable reading values directly from SQLModel objects.
    model_config = ConfigDict(from_attributes=True)

    # Return the option identifier.
    id: UUID

    # Return the option position.
    position: int

    # Return the option text.
    option_text: str

    # Return whether this is the correct option.
    is_correct: bool


# Describe one question in API responses.
class QuestionRead(BaseModel):

    # Enable reading values directly from SQLModel objects.
    model_config = ConfigDict(from_attributes=True)

    # Return question identifiers and ownership.
    id: UUID
    created_by: UUID
    generation_job_id: UUID | None = None

    # Return question content and metadata.
    question_text: str
    question_type: str
    difficulty: str
    explanation: str | None
    status: str
    source_type: str
    topic: str | None
    marks: int
    educational_level: str | None
    language: str
    correct_answer: str | None

    # Return timestamps.
    created_at: datetime
    updated_at: datetime

    # Return nested answer options.
    options: list[QuestionOptionRead] = Field(default_factory=list)
