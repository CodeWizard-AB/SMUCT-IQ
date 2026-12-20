# Import timestamps and identifiers used in student dashboard responses.
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


# Provide quick-access details for an eligible exam.
class StudentDashboardExamRead(BaseModel):
    exam_id: UUID
    title: str
    course_name: str
    teacher_name: str
    instructions: str | None
    total_marks: int
    duration_minutes: int
    starts_at: datetime | None
    ends_at: datetime | None
    availability: Literal["upcoming", "active"]
    attempts_remaining: int | None
    in_progress_attempt_id: UUID | None


# Show only a result that has been released to the student.
class StudentDashboardResultRead(BaseModel):
    result_id: UUID
    exam_id: UUID
    exam_title: str
    obtained_score: int
    max_score: int
    percentage: Decimal
    passed: bool | None
    published_at: datetime | None


# Return the student's counts, recent released results, and quick-access exams.
class StudentDashboardRead(BaseModel):
    welcome_message: str
    available_exam_count: int = Field(
        description="Enrolled upcoming or active exams with attempts remaining.",
    )
    upcoming_exam_count: int = Field(
        description="Available exams whose start time is in the future.",
    )
    active_exam_count: int = Field(
        description="Available exams currently inside their scheduled window.",
    )
    completed_exam_count: int = Field(
        description="Distinct exams with at least one submitted or timed-out attempt.",
    )
    pending_exam_count: int = Field(
        description="Available exams for which the student has not started an attempt.",
    )
    average_score: float | None = Field(
        description="Average percentage across the student's published, graded results.",
    )
    recent_results: list[StudentDashboardResultRead]
    available_exams: list[StudentDashboardExamRead]


# Return one activity item visible in the student's activity feed.
class StudentActivityRead(BaseModel):
    id: UUID
    action: str
    entity_type: str | None
    entity_id: UUID | None
    summary: str
    occurred_at: datetime
