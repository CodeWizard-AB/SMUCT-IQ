# Import response date, identifier, and literal types.
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


# Return exam details visible to an eligible enrolled student.
class StudentExamRead(BaseModel):
    exam_id: UUID
    title: str
    description: str | None
    course_name: str
    teacher_id: UUID
    teacher_name: str
    teacher_email: str
    instructions: str | None
    total_marks: int
    duration_minutes: int
    starts_at: datetime | None
    ends_at: datetime | None
    availability: Literal["upcoming", "active"]
    attempts_remaining: int | None
    in_progress_attempt_id: UUID | None


# Wrap available exam results with pagination information.
class StudentExamListRead(BaseModel):
    items: list[StudentExamRead]
    total: int
    page: int
    page_size: int


# Return the latest completed attempt and its exam details.
class StudentCompletedExamRead(BaseModel):
    exam_id: UUID
    title: str
    description: str | None
    course_name: str
    teacher_id: UUID
    teacher_name: str
    teacher_email: str
    instructions: str | None
    total_marks: int
    duration_minutes: int
    starts_at: datetime | None
    ends_at: datetime | None
    attempt_id: UUID
    attempt_number: int
    attempt_status: Literal["submitted", "timed_out"]
    submitted_at: datetime | None


# Wrap completed exam history with pagination information.
class StudentCompletedExamListRead(BaseModel):
    items: list[StudentCompletedExamRead]
    total: int
    page: int
    page_size: int
