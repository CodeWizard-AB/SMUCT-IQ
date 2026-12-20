# Import APIRouter to combine multiple API routers.
from fastapi import APIRouter

# Import the authentication router.
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.courses import router as courses_router
from backend.app.api.v1.exam_monitoring import router as exam_monitoring_router
from backend.app.api.v1.exams import router as exams_router
from backend.app.api.v1.generation import router as generation_router

# Import the question-bank router.
from backend.app.api.v1.questions import router as questions_router
from backend.app.api.v1.student_attempts import router as student_attempts_router
from backend.app.api.v1.student_dashboard import router as student_dashboard_router
from backend.app.api.v1.student_exams import router as student_exams_router
from backend.app.api.v1.student_performance import router as student_performance_router
from backend.app.api.v1.student_results import attempt_results_router
from backend.app.api.v1.student_results import router as student_results_router
from backend.app.api.v1.teacher_dashboard import router as teacher_dashboard_router
from backend.app.api.v1.teacher_results import (
    exam_results_router,
    result_adjustments_router,
)
from backend.app.api.v1.users import router as users_router

# Create the main version-one API router.
api_router = APIRouter(
    # Set the common URL prefix for version one.
    prefix="/api/v1",
)


# Register the authentication router under version one.
api_router.include_router(auth_router)

# Register question-bank endpoints under version one.
api_router.include_router(questions_router)
api_router.include_router(generation_router)
api_router.include_router(courses_router)
api_router.include_router(exams_router)
api_router.include_router(exam_monitoring_router)
api_router.include_router(student_dashboard_router)
api_router.include_router(student_exams_router)
api_router.include_router(student_performance_router)
api_router.include_router(student_attempts_router)
api_router.include_router(student_results_router)
api_router.include_router(attempt_results_router)
api_router.include_router(exam_results_router)
api_router.include_router(result_adjustments_router)
api_router.include_router(teacher_dashboard_router)
api_router.include_router(users_router)
