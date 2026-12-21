import asyncio

import flet as ft

from frontend.pages.teacher.ai_generate_screen import ai_generate_screen
from frontend.pages.teacher.courses_screen import courses_screen
from frontend.pages.teacher.create_question_screen import create_question_screen
from frontend.pages.teacher.exam_results_screen import exam_results_screen
from frontend.pages.teacher.exams_screen import create_exam_screen, exams_screen
from frontend.pages.teacher.overview_screen import overview_screen
from frontend.pages.teacher.question_bank_screen import question_bank_screen
from frontend.services import api as api_client
from frontend.services import (
    course_service,
    dashboard_service,
    exam_results_service,
    exam_service,
    generation_service,
    question_service,
)


class PageStub:
    def __init__(self):
        self.services = []

    def run_task(self, _task, *_args):
        return None

    def update(self):
        return None


def test_teacher_screens_build_flet_controls():
    page = PageStub()
    exam = {
        "id": "exam-1",
        "title": "Final exam",
        "course_id": "course-1",
        "duration": 30,
        "total_marks": 10,
        "question_count": 1,
        "status": "Published",
        "starts_at": None,
        "ends_at": None,
        "questions": [],
    }

    controls = [
        overview_screen(page, {"generate_questions": lambda: None, "create_exam": lambda: None}),
        courses_screen(page),
        question_bank_screen(page),
        create_question_screen(page),
        ai_generate_screen(page),
        exams_screen(page, {"open": lambda control: None}),
        create_exam_screen(page),
        exam_results_screen(page, exam, lambda: None),
    ]

    assert all(isinstance(control, ft.Control) for control in controls)
def test_course_exam_question_dashboard_and_generation_contracts(monkeypatch):
    calls = []

    async def fake_request(method, path, data=None, **kwargs):
        calls.append((method, path, data, kwargs))
        if path.startswith("/api/v1/teacher/dashboard/activity"):
            return [{"id": "activity-1", "summary": "Exam published", "action": "publish"}]
        if path.startswith("/api/v1/teacher/dashboard/upcoming-exams"):
            return []
        if path == "/api/v1/courses/course-1":
            return {
                "id": "course-1",
                "course_code": "CS-101",
                "name": "Computer Science",
                "is_active": True,
            }
        if path == "/api/v1/courses?page=1&page_size=100&search=computer&is_active=true":
            return {"items": [], "total": 0}
        if path == "/api/v1/exams/exam-1":
            return {"id": "exam-1", "title": "Final exam", "status": "published"}
        if path == (
            "/api/v1/exams?page=1&page_size=100&search=final"
            "&status=published&course_id=course-1"
        ):
            return {"items": [], "total": 0}
        if path == "/api/v1/questions/question-1":
            return {
                "id": "question-1",
                "question_text": "Choose one",
                "question_type": "mcq",
                "options": [
                    {"option_text": "A", "is_correct": True},
                    {"option_text": "B", "is_correct": False},
                ],
            }
        if path == "/api/v1/generation/jobs":
            return [{"id": "job-1", "status": "completed", "files": []}]
        if path == "/api/v1/generation/jobs/job-1":
            return {"id": "job-1", "status": "completed"}
        if method == "POST" and path == "/api/v1/generation/questions":
            return {"id": "job-2", "status": "processing"}
        raise AssertionError(f"Unexpected request: {method} {path}")

    monkeypatch.setattr(course_service, "request", fake_request)
    monkeypatch.setattr(exam_service, "request", fake_request)
    monkeypatch.setattr(question_service, "request", fake_request)
    monkeypatch.setattr(dashboard_service, "request", fake_request)
    monkeypatch.setattr(generation_service, "request", fake_request)

    async def exercise():
        activity = await dashboard_service.list_activity()
        upcoming = await dashboard_service.list_upcoming()
        course = await course_service.get_course("course-1")
        courses = await course_service.list_courses("computer", is_active=True)
        exam = await exam_service.get_exam("exam-1")
        exams = await exam_service.list_exams(
            "final",
            status="published",
            course_id="course-1",
        )
        question = await question_service.get_question("question-1")
        jobs = await generation_service.list_jobs()
        job = await generation_service.get_job("job-1")
        existing_job = await generation_service.generate(
            "existing",
            text="Existing question text",
        )
        return activity, upcoming, course, courses, exam, exams, question, jobs, job, existing_job

    (
        activity,
        upcoming,
        course,
        courses,
        exam,
        exams,
        question,
        jobs,
        job,
        existing_job,
    ) = asyncio.run(exercise())

    assert activity[0]["summary"] == "Exam published"
    assert upcoming == []
    assert course["code"] == "CS-101"
    assert courses == exams == []
    assert exam["id"] == "exam-1"
    assert question["correct"] == "A"
    assert jobs[0]["id"] == job["id"] == "job-1"
    assert existing_job["id"] == "job-2"
    generation_request = calls[-1]
    assert generation_request[2]["input_type"] == "existing"
    assert generation_request[2]["source_text"] == "Existing question text"


def test_exam_monitoring_result_and_adjustment_endpoints(monkeypatch):
    calls = []

    async def fake_request(method, path, data=None, **kwargs):
        calls.append((method, path, data))
        if path.endswith("/statistics"):
            return {
                "total_enrolled_students": 2,
                "students_attempted": 1,
                "students_not_attempted": 1,
                "students_completed": 1,
                "participation_percentage": 50,
                "completion_percentage": 50,
            }
        if path.endswith("/analytics"):
            return {
                "total_results": 1,
                "completed_results": 1,
                "pending_grading_results": 0,
                "class_average": None,
                "highest_score": None,
                "lowest_score": None,
                "question_performance": [],
            }
        if path.endswith("/attempts/attempt-1"):
            return {
                "attempt_id": "attempt-1",
                "student_name": "A Student",
                "questions": [
                    {
                        "position": 1,
                        "question_text": "Choose one",
                        "marks": 2,
                        "selected_option_text": "A",
                        "grading_status": "complete",
                        "options": [{"option_text": "A", "is_correct": True}],
                    }
                ],
            }
        if path.endswith("/participants?page=1&page_size=100"):
            return {
                "items": [
                    {
                        "student_id": "student-1",
                        "student_name": "A Student",
                        "enrollment_status": "active",
                        "has_attempted": True,
                        "attempt_count": 1,
                        "latest_attempt_id": "attempt-1",
                    }
                ],
                "total": 1,
            }
        if path.endswith("/attempts?page=1&page_size=100&status=submitted"):
            return {
                "items": [
                    {
                        "attempt_id": "attempt-1",
                        "student_id": "student-1",
                        "student_name": "A Student",
                        "status": "submitted",
                        "grading_status": "complete",
                    }
                ],
                "total": 1,
            }
        if path.endswith("/results?page=1&page_size=100"):
            return {
                "items": [
                    {
                        "result_id": "result-1",
                        "attempt_id": "attempt-1",
                        "student_id": "student-1",
                        "student_name": "A Student",
                        "total_marks": 2,
                        "obtained_marks": 2,
                        "grading_status": "complete",
                        "publication_status": "published",
                    }
                ],
                "total": 1,
            }
        if path.endswith("/results/student-1"):
            return {
                "student_id": "student-1",
                "student_name": "A Student",
                "results": [],
            }
        if method == "PATCH" and path == "/api/v1/results/result-1":
            return {"result": {"result_id": "result-1"}, "adjustment": {}}
        raise AssertionError(f"Unexpected request: {method} {path}")

    async def fake_request_text(method, path, **kwargs):
        calls.append((method, path, None))
        assert kwargs["auth"] is True
        return "student,score\r\nA Student,2"

    monkeypatch.setattr(exam_results_service, "request", fake_request)
    monkeypatch.setattr(exam_results_service, "request_text", fake_request_text)

    async def exercise():
        statistics = await exam_results_service.get_statistics("exam-1")
        analytics = await exam_results_service.get_analytics("exam-1")
        attempts = await exam_results_service.list_attempts("exam-1", status="submitted")
        detail = await exam_results_service.get_attempt_details("exam-1", "attempt-1")
        participants = await exam_results_service.list_participants("exam-1")
        results = await exam_results_service.list_results("exam-1")
        student_results = await exam_results_service.get_student_results("exam-1", "student-1")
        csv_text = await exam_results_service.export_results_csv("exam-1")
        adjusted = await exam_results_service.adjust_result("result-1", 2, "Verified")
        return (
            statistics,
            analytics,
            attempts,
            detail,
            participants,
            results,
            student_results,
            csv_text,
            adjusted,
        )

    (
        statistics,
        analytics,
        attempts,
        detail,
        participants,
        results,
        student_results,
        csv_text,
        adjusted,
    ) = asyncio.run(exercise())

    assert statistics["not_attempted"] == 1
    assert analytics["average"] is None
    assert attempts[0]["student_id"] == participants[0]["student_id"] == "student-1"
    assert detail["questions"][0]["student_answer"] == "A"
    assert results[0]["id"] == "result-1"
    assert student_results["student"] == "A Student"
    assert csv_text.startswith("student,score")
    assert adjusted["id"] == "result-1"
    assert any(path.endswith("/attempts/attempt-1") for _, path, _ in calls)
    assert any(path.endswith("/participants?page=1&page_size=100") for _, path, _ in calls)
    assert any(path.endswith("/results/student-1") for _, path, _ in calls)
    assert any(path.endswith("/results/export") for _, path, _ in calls)
    assert calls[-1] == (
        "PATCH",
        "/api/v1/results/result-1",
        {"obtained_marks": 2, "reason": "Verified"},
    )


def test_text_api_client_uses_auth_and_returns_csv_body(monkeypatch):
    calls = []

    class Response:
        status_code = 200
        is_error = False
        text = "student,score\r\nA Student,2"

    async def fake_send(method, path, token=None, timeout=30):
        calls.append((method, path, token, timeout))
        return Response()

    monkeypatch.setattr(api_client, "_send", fake_send)
    monkeypatch.setattr(api_client.session, "access_token", "access-token")

    csv_text = asyncio.run(
        api_client.request_text(
            "GET",
            "/api/v1/exams/exam-1/results/export",
            auth=True,
        )
    )

    assert csv_text == "student,score\r\nA Student,2"
    assert calls == [
        ("GET", "/api/v1/exams/exam-1/results/export", "access-token", 30)
    ]
