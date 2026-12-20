# Import response date, identifier, and literal types.
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


# Describe a recent teacher or student action tied to the teacher's resources.
class TeacherActivityRead(BaseModel):
    id: UUID
    actor_user_id: UUID | None
    actor_name: str | None
    action: str
    entity_type: str | None
    entity_id: UUID | None
    summary: str
    occurred_at: datetime


# Show an upcoming exam and its course context.
class TeacherUpcomingExamRead(BaseModel):
    exam_id: UUID
    title: str
    course_name: str
    starts_at: datetime
    ends_at: datetime | None
    duration_minutes: int
    status: Literal["scheduled", "published"]
    question_count: int
    total_marks: int


# Point dashboard quick actions at their corresponding create APIs.
class TeacherQuickActionRead(BaseModel):
    key: Literal["generate_questions", "create_exam"]
    label: str
    method: Literal["POST"]
    endpoint: str


# Summarize teacher-owned question, exam, attempt, and result activity.
class TeacherDashboardRead(BaseModel):
    total_questions: int = Field(
        description="All questions in the teacher's question bank.",
    )
    total_exams: int = Field(
        description="All exams created by the teacher, including archived exams.",
    )
    published_exam_count: int = Field(
        description="Scheduled and currently published exams.",
    )
    draft_exam_count: int
    total_student_attempts: int = Field(
        description="All attempts on the teacher's exams, in any attempt state.",
    )
    average_student_score: float | None = Field(
        description="Average percentage across fully graded attempts on the teacher's exams.",
    )
    recent_activity: list[TeacherActivityRead]
    upcoming_exams: list[TeacherUpcomingExamRead]
    quick_actions: list[TeacherQuickActionRead]
