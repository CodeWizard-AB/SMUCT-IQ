# Import timestamps, precise percentages, and identifiers for chartable data.
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


# Show one released score for a student's performance trend.
class StudentPerformancePointRead(BaseModel):
    attempt_id: UUID
    exam_id: UUID
    exam_title: str
    course_id: UUID
    subject: str
    course_code: str | None
    submitted_at: datetime
    percentage: Decimal


# Summarize released performance in one course.
class StudentSubjectPerformanceRead(BaseModel):
    course_id: UUID
    subject: str
    course_code: str | None
    exams_completed: int
    average_score: Decimal
    highest_score: Decimal
    lowest_score: Decimal


# Return progress totals, released scores, and chart-ready series.
class StudentPerformanceRead(BaseModel):
    total_exams_attempted: int = Field(
        description="Count of all examination attempts started, including active attempts.",
    )
    total_exams_completed: int = Field(
        description="Count of submitted or timed-out examination attempts.",
    )
    average_score: Decimal | None = Field(
        description="Average percentage across fully graded, published results.",
    )
    highest_score: Decimal | None = Field(
        description="Highest published percentage, or null when no score is released.",
    )
    lowest_score: Decimal | None = Field(
        description="Lowest published percentage, or null when no score is released.",
    )
    recent_performance: list[StudentPerformancePointRead]
    subject_performance: list[StudentSubjectPerformanceRead]


# Show one attempt in the student's paginated examination history.
class StudentExamHistoryItemRead(BaseModel):
    attempt_id: UUID
    exam_id: UUID
    exam_title: str
    course_id: UUID
    subject: str
    course_code: str | None
    attempt_number: int
    status: str
    started_at: datetime
    submitted_at: datetime | None
    total_marks: int
    obtained_marks: int | None = Field(
        description="Hidden until the result is fully graded and published.",
    )
    percentage: Decimal | None = Field(
        description="Hidden until the result is fully graded and published.",
    )
    grading_status: str | None
    publication_status: str | None


# Wrap history entries with pagination metadata.
class StudentExamHistoryRead(BaseModel):
    items: list[StudentExamHistoryItemRead]
    total: int
    page: int
    page_size: int


# Aggregate a student's released marks for a subject topic.
class StudentTopicPerformanceItemRead(BaseModel):
    course_id: UUID
    subject: str
    course_code: str | None
    topic: str
    attempts_count: int
    questions_count: int
    total_marks: int
    obtained_marks: int
    average_score: Decimal


# Wrap topic breakdowns with pagination metadata.
class StudentTopicPerformanceRead(BaseModel):
    items: list[StudentTopicPerformanceItemRead]
    total: int
    page: int
    page_size: int
