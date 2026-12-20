# Import response timestamps and identifiers for teacher monitoring views.
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


# Return one attempt summary with identifying student and timing information.
class TeacherExamAttemptRead(BaseModel):
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    student_name: str
    student_email: str
    attempt_number: int
    status: Literal["in_progress", "submitted", "timed_out"]
    grading_status: str
    started_at: datetime
    expires_at: datetime
    submitted_at: datetime | None
    time_spent_seconds: int | None
    total_marks: int


# Paginate attempts for a teacher-owned exam.
class TeacherExamAttemptListRead(BaseModel):
    items: list[TeacherExamAttemptRead]
    total: int
    page: int
    page_size: int


# Include an option and its answer key in the teacher's answer review.
class TeacherAttemptOptionRead(BaseModel):
    id: UUID
    position: int
    option_text: str
    is_correct: bool


# Show one attempt question and the student's saved or graded answer.
class TeacherAttemptQuestionRead(BaseModel):
    question_id: UUID
    source_question_id: UUID | None
    position: int
    question_text: str
    question_type: str
    topic: str | None
    difficulty: str | None
    marks: int
    correct_answer: str | None
    explanation: str | None
    answer_text: str | None
    selected_option_id: UUID | None
    selected_option_text: str | None
    answered_at: datetime | None
    is_correct: bool | None
    awarded_marks: int | None
    grading_status: str
    feedback: str | None
    options: list[TeacherAttemptOptionRead]


# Return one attempt and its ordered question-by-question responses.
class TeacherExamAttemptDetailRead(TeacherExamAttemptRead):
    questions: list[TeacherAttemptQuestionRead]


# Include active enrollment and attempt status for each exam participant.
class TeacherExamParticipantRead(BaseModel):
    student_id: UUID
    student_name: str
    student_email: str
    enrollment_status: str
    enrolled_at: datetime
    has_attempted: bool
    attempt_count: int
    latest_attempt_id: UUID | None
    latest_attempt_status: str | None
    latest_attempt_started_at: datetime | None
    latest_submission_at: datetime | None


# Paginate the enrolled students for an exam.
class TeacherExamParticipantListRead(BaseModel):
    items: list[TeacherExamParticipantRead]
    total: int
    page: int
    page_size: int


# Summarize enrollment, participation, and attempt completion.
class TeacherExamStatisticsRead(BaseModel):
    exam_id: UUID
    total_enrolled_students: int
    students_attempted: int
    students_not_attempted: int
    students_completed: int
    participation_percentage: float
    completion_percentage: float
    total_attempts: int
    in_progress_attempts: int
    submitted_attempts: int
    timed_out_attempts: int
    completed_attempts: int
