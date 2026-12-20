# Import result dates, precise scores, and UUID identifiers.
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


# Return one attempt's teacher-visible result and release state.
class TeacherExamResultRead(BaseModel):
    result_id: UUID
    attempt_id: UUID
    student_id: UUID
    student_name: str
    student_email: str
    attempt_number: int
    submitted_at: datetime | None
    total_marks: int
    obtained_marks: int = Field(
        description="May be provisional while manual grading is pending.",
    )
    percentage: Decimal | None
    passed: bool | None
    grading_status: str
    publication_status: str
    published_at: datetime | None


# Paginate results for one exam.
class TeacherExamResultsListRead(BaseModel):
    items: list[TeacherExamResultRead]
    total: int
    page: int
    page_size: int


# Return every attempt result for one student in the selected exam.
class TeacherStudentExamResultsRead(BaseModel):
    student_id: UUID
    student_name: str
    student_email: str
    results: list[TeacherExamResultRead]


# Summarize score and question performance for a teacher-owned exam.
class TeacherQuestionPerformanceRead(BaseModel):
    question_id: UUID | None
    question_text: str
    position: int
    attempts_graded: int
    correct_answers: int
    correctness_known_count: int
    total_marks_awarded: int
    total_marks_available: int
    score_percentage: Decimal


# Provide class-level and per-question analytics.
class TeacherExamAnalyticsRead(BaseModel):
    exam_id: UUID
    total_attempts: int
    total_results: int
    completed_results: int
    pending_grading_results: int
    class_average: Decimal | None
    highest_score: Decimal | None
    lowest_score: Decimal | None
    question_performance: list[TeacherQuestionPerformanceRead]


# Accept a score correction with a required audit reason.
class TeacherResultAdjustmentRequest(BaseModel):
    obtained_marks: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=10000)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("An adjustment reason cannot be blank.")
        return normalized


# Describe the immutable audit record for one score adjustment.
class TeacherResultAdjustmentRead(BaseModel):
    id: UUID
    result_id: UUID
    adjusted_by: UUID | None
    previous_score: int
    adjusted_score: int
    reason: str
    adjusted_at: datetime


# Return the updated result together with its audit record.
class TeacherResultAdjustmentResponse(BaseModel):
    result: TeacherExamResultRead
    adjustment: TeacherResultAdjustmentRead
