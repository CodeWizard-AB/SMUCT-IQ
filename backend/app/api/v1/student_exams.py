# Import UUID and Literal types for exam routes and filters.
from typing import Literal
from uuid import UUID

# Import FastAPI route, dependency, and query tools.
from fastapi import APIRouter, Depends, HTTPException, Query, status

# Import SQLModel session dependencies.
from sqlmodel import Session

# Reuse student authorization and the shared database session.
from backend.app.api.v1.student_dashboard import require_student
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import student exam response schemas and service operations.
from backend.app.schemas.student_exams import (
    StudentCompletedExamListRead,
    StudentExamListRead,
    StudentExamRead,
)
from backend.app.services.student_exam_service import (
    get_available_student_exam,
    list_available_student_exams,
    list_completed_student_exams,
)

# Group student exam discovery and history endpoints.
router = APIRouter(prefix="/student/exams", tags=["Student Exams"])


# List eligible exams with optional search and availability filtering.
@router.get("", response_model=StudentExamListRead)
def get_student_exams(
    search: str | None = Query(default=None, min_length=1, max_length=200),
    availability: Literal["upcoming", "active"] | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentExamListRead:
    return list_available_student_exams(
        session,
        current_user.id,
        search.strip() if search else None,
        availability,
        page,
        page_size,
    )


# List eligible exams whose start time is in the future.
@router.get("/upcoming", response_model=StudentExamListRead)
def get_upcoming_student_exams(
    search: str | None = Query(default=None, min_length=1, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentExamListRead:
    return list_available_student_exams(
        session,
        current_user.id,
        search.strip() if search else None,
        "upcoming",
        page,
        page_size,
    )


# List completed exam history, showing one latest attempt per exam.
@router.get("/completed", response_model=StudentCompletedExamListRead)
def get_completed_student_exams(
    search: str | None = Query(default=None, min_length=1, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentCompletedExamListRead:
    return list_completed_student_exams(
        session,
        current_user.id,
        search.strip() if search else None,
        page,
        page_size,
    )


# Return details only when the student can currently access the exam.
@router.get("/{exam_id}", response_model=StudentExamRead)
def get_student_exam(
    exam_id: UUID,
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentExamRead:
    exam = get_available_student_exam(session, current_user.id, exam_id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    return exam
