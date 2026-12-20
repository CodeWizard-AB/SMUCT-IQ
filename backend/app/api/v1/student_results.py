# Import UUID types and FastAPI route/query helpers.
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

# Import database sessions.
from sqlmodel import Session

# Reuse student authorization and the shared database session.
from backend.app.api.v1.student_dashboard import require_student
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import result schemas and student result service operations.
from backend.app.schemas.student_results import (
    StudentResultDetailRead,
    StudentResultListRead,
)
from backend.app.services.student_result_service import (
    get_attempt_result,
    get_student_result,
    list_student_results,
)

# Group student exam result endpoints.
router = APIRouter(prefix="/student/results", tags=["Student Results"])
attempt_results_router = APIRouter(tags=["Student Results"])


# List the authenticated student's exam results and release statuses.
@router.get("", response_model=StudentResultListRead)
def get_student_results(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentResultListRead:
    return list_student_results(
        session,
        current_user.id,
        page,
        page_size,
    )


# Return one result only when it belongs to the authenticated student.
@router.get("/{result_id}", response_model=StudentResultDetailRead)
def get_result(
    result_id: UUID,
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentResultDetailRead:
    result = get_student_result(session, current_user.id, result_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Result not found.",
        )
    return result


# Return the student's result associated with one attempt.
@attempt_results_router.get(
    "/attempts/{attempt_id}/result",
    response_model=StudentResultDetailRead,
)
def get_result_for_attempt(
    attempt_id: UUID,
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentResultDetailRead:
    result = get_attempt_result(session, current_user.id, attempt_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Result not found.",
        )
    return result
