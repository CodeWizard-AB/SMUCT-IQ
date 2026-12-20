# Import CSV response handling, UUIDs, and FastAPI endpoint tools.
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlmodel import Session

# Reuse teacher authentication and the teacher-owned exam lookup.
from backend.app.api.v1.exams import require_teacher
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import teacher result schemas and adjustment request data.
from backend.app.schemas.teacher_results import (
    TeacherExamAnalyticsRead,
    TeacherExamResultsListRead,
    TeacherResultAdjustmentRequest,
    TeacherResultAdjustmentResponse,
    TeacherStudentExamResultsRead,
)
from backend.app.services.exam_service import get_teacher_exam

# Import result reporting, analytics, export, and adjustment services.
from backend.app.services.teacher_result_service import (
    TeacherResultNotFoundError,
    TeacherResultStateError,
    adjust_exam_result,
    export_exam_results_csv,
    get_exam_analytics,
    get_student_exam_results,
    list_exam_results,
)

# Group teacher result views by exam and score adjustment routes.
exam_results_router = APIRouter(prefix="/exams", tags=["Exam Results"])
result_adjustments_router = APIRouter(tags=["Exam Results"])


# List paginated student results for a teacher-owned exam.
@exam_results_router.get(
    "/{exam_id}/results",
    response_model=TeacherExamResultsListRead,
)
def get_exam_results(
    exam_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherExamResultsListRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    return list_exam_results(session, exam.id, page, page_size)


# Export results before the student-ID route so the static path is matched.
@exam_results_router.get(
    "/{exam_id}/results/export",
    response_class=Response,
)
def export_exam_results(
    exam_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> Response:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    return Response(
        content=export_exam_results_csv(session, exam.id),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="exam-{exam.id}-results.csv"'
            ),
        },
    )


# Return all results for one student within a teacher-owned exam.
@exam_results_router.get(
    "/{exam_id}/results/{student_id}",
    response_model=TeacherStudentExamResultsRead,
)
def get_student_exam_result(
    exam_id: UUID,
    student_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherStudentExamResultsRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    result = get_student_exam_results(session, exam.id, student_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student results not found.",
        )
    return result


# Return class-level scores and question-wise performance for an exam.
@exam_results_router.get(
    "/{exam_id}/analytics",
    response_model=TeacherExamAnalyticsRead,
)
def get_exam_result_analytics(
    exam_id: UUID,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherExamAnalyticsRead:
    exam = get_teacher_exam(session, exam_id, current_user.id)
    if exam is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exam not found.",
        )
    return get_exam_analytics(session, exam.id)


# Adjust a completed result and retain the teacher's reason in the audit log.
@result_adjustments_router.patch(
    "/results/{result_id}",
    response_model=TeacherResultAdjustmentResponse,
)
def patch_exam_result(
    result_id: UUID,
    data: TeacherResultAdjustmentRequest,
    current_user: User = Depends(require_teacher),
    session: Session = Depends(get_session),
) -> TeacherResultAdjustmentResponse:
    try:
        return adjust_exam_result(
            session,
            result_id,
            current_user.id,
            data.obtained_marks,
            data.reason,
        )
    except TeacherResultNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except TeacherResultStateError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
