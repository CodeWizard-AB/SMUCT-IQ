# Import FastAPI dependencies and pagination query helpers.
from fastapi import APIRouter, Depends, Query

# Import the shared SQLModel session and user model.
from sqlmodel import Session

# Reuse student authorization and the database session dependency.
from backend.app.api.v1.student_dashboard import require_student
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import student performance response schemas.
from backend.app.schemas.student_performance import (
    StudentExamHistoryRead,
    StudentPerformanceRead,
    StudentTopicPerformanceRead,
)

# Import the performance overview, history, and topic operations.
from backend.app.services.student_performance_service import (
    get_student_performance,
    list_student_exam_history,
    list_student_topic_performance,
)

# Group the authenticated student's performance endpoints.
router = APIRouter(
    prefix="/student/performance",
    tags=["Student Performance"],
)


# Return progress totals and chart-ready published score summaries.
@router.get("", response_model=StudentPerformanceRead)
def get_performance(
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentPerformanceRead:
    return get_student_performance(session, current_user.id)


# Return all exam attempts, masking scores that have not been released.
@router.get("/history", response_model=StudentExamHistoryRead)
def get_performance_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentExamHistoryRead:
    return list_student_exam_history(
        session,
        current_user.id,
        page,
        page_size,
    )


# Return topic-level scores from fully graded and published attempts.
@router.get("/topics", response_model=StudentTopicPerformanceRead)
def get_topic_performance(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_student),
    session: Session = Depends(get_session),
) -> StudentTopicPerformanceRead:
    return list_student_topic_performance(
        session,
        current_user.id,
        page,
        page_size,
    )
