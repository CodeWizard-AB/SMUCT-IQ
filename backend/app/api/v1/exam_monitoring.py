# Import query filter types and UUIDs for teacher exam monitoring routes.
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session

# Reuse the teacher guard and teacher-owned exam lookup.
from backend.app.api.v1.exams import require_teacher
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import monitoring response models.
from backend.app.schemas.exam_monitoring import (
    TeacherExamAttemptDetailRead,
    TeacherExamAttemptListRead,
    TeacherExamParticipantListRead,
    TeacherExamStatisticsRead,
)

# Import the attempt, participant, and statistics services.
from backend.app.services.exam_monitoring_service import (
    get_exam_attempt_detail,
    get_exam_statistics,
    list_exam_attempts,
    list_exam_participants,
)
from backend.app.services.exam_service import get_teacher_exam

# Group teacher monitoring routes under the exam API.
router = APIRouter(prefix="/exams", tags=["Exam Monitoring"])


# List attempts for a teacher-owned exam, optionally filtered by status.
@router.get(
    "/{exam_id}/attempts",
    response_model=TeacherExamAttemptListRead,
)
def get_exam_attempts(
    exam_id: UUID,
    status_filter: Literal["in_progress", "submitted", "timed_out"] | None = Query(
        default=None,
        alias="status",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherExamAttemptListRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    return list_exam_attempts(
        session,
        exam.id,
        status_filter,
        page,
        page_size,
    )


# Return a student's saved answers for an attempt in a teacher-owned exam.
@router.get(
    "/{exam_id}/attempts/{attempt_id}",
    response_model=TeacherExamAttemptDetailRead,
)
def get_exam_attempt(
    exam_id: UUID,
    attempt_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherExamAttemptDetailRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    attempt = get_exam_attempt_detail(session, exam.id, attempt_id)
    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attempt not found.",
        )
    return attempt


# List active course enrollees, including students who have not attempted.
@router.get(
    "/{exam_id}/participants",
    response_model=TeacherExamParticipantListRead,
)
def get_exam_participants(
    exam_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherExamParticipantListRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    return list_exam_participants(
        session,
        exam.id,
        exam.course_id,
        page,
        page_size,
    )


# Return participation and completion metrics for a teacher-owned exam.
@router.get(
    "/{exam_id}/statistics",
    response_model=TeacherExamStatisticsRead,
)
def get_exam_participation_statistics(
    exam_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherExamStatisticsRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    return get_exam_statistics(session, exam.id, exam.course_id)
