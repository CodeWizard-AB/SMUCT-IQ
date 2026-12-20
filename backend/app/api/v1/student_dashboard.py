# Import FastAPI dependencies and route helpers.
from fastapi import APIRouter, Depends, HTTPException, Query, status

# Import SQLModel session and role lookup tools.
from sqlmodel import Session, select

# Import current-user and database dependencies.
from backend.app.core.dependencies import get_current_user
from backend.app.database.session import get_session

# Import role and user models for student authorization.
from backend.app.models.role import Role
from backend.app.models.user import User
from backend.app.models.user_role import UserRole

# Import student dashboard response schemas.
from backend.app.schemas.student_dashboard import (
    StudentActivityRead,
    StudentDashboardExamRead,
    StudentDashboardRead,
)

# Import the dashboard data services.
from backend.app.services.student_dashboard_service import (
    get_student_dashboard,
    list_student_activity,
    list_student_upcoming_exams,
)

# Group endpoints for the authenticated student's overview.
router = APIRouter(prefix="/student/dashboard", tags=["Student Dashboard"])


# Require a verified, active user with the student role.
def require_student(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> User:
    statement = (
        select(Role.id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(
            UserRole.user_id == current_user.id,
            Role.name == "student",
        )
    )
    if session.exec(statement).first() is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student role required.",
        )
    return current_user


# Return the student's personal exam summary and quick links.
@router.get("", response_model=StudentDashboardRead)
def get_dashboard(
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentDashboardRead:
    return get_student_dashboard(session, current_user)


# Return recent activity involving the authenticated student.
@router.get("/activity", response_model=list[StudentActivityRead])
def get_dashboard_activity(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> list[StudentActivityRead]:
    return list_student_activity(session, current_user.id, limit)


# Return upcoming exams available through the student's active enrollments.
@router.get(
    "/upcoming-exams",
    response_model=list[StudentDashboardExamRead],
)
def get_dashboard_upcoming_exams(
    limit: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> list[StudentDashboardExamRead]:
    return list_student_upcoming_exams(session, current_user.id, limit)
