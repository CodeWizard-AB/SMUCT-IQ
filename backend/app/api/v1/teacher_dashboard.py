# Import FastAPI router and query parameter tools.
from fastapi import APIRouter, Depends, Query

# Import SQLModel session dependencies.
from sqlmodel import Session

# Reuse the teacher authorization used by exam-management endpoints.
from backend.app.api.v1.exams import require_teacher
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import response schemas and dashboard service functions.
from backend.app.schemas.teacher_dashboard import (
    TeacherActivityRead,
    TeacherDashboardRead,
    TeacherUpcomingExamRead,
)
from backend.app.services.teacher_dashboard_service import (
    get_teacher_dashboard,
    list_teacher_activity,
    list_teacher_upcoming_exams,
)

# Group endpoints for the authenticated teacher's overview.
router = APIRouter(prefix="/teacher/dashboard", tags=["Teacher Dashboard"])


# Return the teacher's statistics, activity, upcoming exams, and quick actions.
@router.get("", response_model=TeacherDashboardRead)
def get_dashboard(
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherDashboardRead:
    return get_teacher_dashboard(session, current_user)


# Return recent activity involving the teacher or their resources.
@router.get("/activity", response_model=list[TeacherActivityRead])
def get_dashboard_activity(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> list[TeacherActivityRead]:
    return list_teacher_activity(session, current_user.id, limit)


# Return the teacher's upcoming published or scheduled exams.
@router.get(
    "/upcoming-exams",
    response_model=list[TeacherUpcomingExamRead],
)
def get_dashboard_upcoming_exams(
    limit: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> list[TeacherUpcomingExamRead]:
    return list_teacher_upcoming_exams(session, current_user.id, limit)
