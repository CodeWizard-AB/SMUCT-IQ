# Import precise percentages, timestamps, and identifiers for result views.
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


# Show one attempt result while hiding score values until publication.
class StudentResultSummaryRead(BaseModel):
    result_id: UUID
    attempt_id: UUID
    exam_id: UUID
    exam_title: str
    submitted_at: datetime | None
    total_marks: int
    obtained_marks: int | None = Field(
        description="Hidden until the result is both graded and published.",
    )
    percentage: Decimal | None = Field(
        description="Hidden until the result is both graded and published.",
    )
    passed: bool | None = Field(
        description="Null until a pass mark is configured and the result is released.",
    )
    grading_status: str = Field(
        description="May remain pending when manual grading is required.",
    )
    publication_status: str = Field(
        description="Pending until the exam's release policy is satisfied.",
    )
    published_at: datetime | None


# Expose correctness and explanations only after teacher-controlled release.
class StudentResultOptionRead(BaseModel):
    id: UUID
    position: int
    option_text: str
    is_selected: bool
    is_correct: bool


# Show one answer review item only when answer review is enabled.
class StudentResultQuestionRead(BaseModel):
    question_id: UUID
    position: int
    question_text: str
    question_type: Literal["mcq", "true_false", "short_answer"]
    marks: int
    student_answer: str | None
    correct_answer: str | None
    is_correct: bool | None
    awarded_marks: int | None
    explanation: str | None
    options: list[StudentResultOptionRead]


# Include per-question answer review only when it has been released.
class StudentResultDetailRead(StudentResultSummaryRead):
    # State whether the teacher has enabled post-release answer review.
    answer_review_available: bool = Field(
        description="True only after publication when answer review is enabled.",
    )
    questions: list[StudentResultQuestionRead]


# Wrap the student's results with pagination information.
class StudentResultListRead(BaseModel):
    items: list[StudentResultSummaryRead]
    total: int
    page: int
    page_size: int
