import asyncio

import flet as ft

from frontend.pages.student.exams_screen import exam_card, instructions_screen
from frontend.pages.student.overview_screen import overview_screen
from frontend.pages.student.performance_screen import performance_screen
from frontend.pages.student.quiz_screen import quiz_screen
from frontend.pages.student.results_screen import attempt_result_screen, history_screen
from frontend.services import attempt_service, result_service, student_service


class PageStub:
    def run_task(self, _task, *_args):
        return None

    def update(self):
        return None


def test_student_screens_build_flet_controls():
    page = PageStub()
    exam = {
        "id": "exam-1",
        "title": "Systems",
        "course": "Operating Systems",
        "teacher": "Instructor",
        "instructions": "Read each question.",
        "description": "",
        "minutes": 30,
        "marks": 20,
        "attempts_left": 1,
        "starts_at": None,
        "ends_at": None,
        "availability": "active",
        "in_progress_id": None,
    }

    controls = [
        exam_card(exam, lambda _: None),
        instructions_screen(page, exam, lambda _: None, lambda: None),
        overview_screen(page, lambda _: None),
        performance_screen(page),
        quiz_screen(
            page,
            {"on_leave": lambda _callback: None},
            exam,
            {
                "id": "attempt-1",
                "seconds": 900,
                "questions": [
                    {
                        "id": "question-1",
                        "text": "Choose one",
                        "marks": 2,
                        "options": [{"id": "option-1", "text": "A"}],
                        "selected_option_id": None,
                        "answer_text": "",
                    }
                ],
            },
            lambda _exam, _attempt, _notice: None,
        ),
        attempt_result_screen(page, "attempt-1", "Systems", lambda: None),
        history_screen(page, lambda _result_id, _attempt_id, _title: None),
    ]

    assert all(isinstance(control, ft.Control) for control in controls)


def test_student_dashboard_and_exam_endpoints_use_api_contract(monkeypatch):
    calls = []

    async def fake_request(method, path, **kwargs):
        calls.append((method, path, kwargs))
        if path.endswith("/dashboard"):
            return {
                "welcome_message": "Welcome",
                "available_exam_count": 2,
                "upcoming_exam_count": 1,
                "active_exam_count": 1,
                "completed_exam_count": 3,
                "pending_exam_count": 1,
                "average_score": None,
                "recent_results": [],
                "available_exams": [],
            }
        if path.endswith("/activity?limit=20"):
            return [{"id": "activity-1", "summary": "Attempt submitted", "action": "submit"}]
        if path.endswith("/upcoming-exams?limit=10"):
            return []
        if "/student/exams/" in path and "?" not in path:
            return {
                "exam_id": "exam-1",
                "title": "Systems",
                "course_name": "Operating Systems",
                "teacher_name": "Instructor",
                "availability": "active",
                "duration_minutes": 30,
                "total_marks": 20,
            }
        if path.endswith("/exams/upcoming?page=1&page_size=100&search=systems"):
            return {
                "items": [
                    {
                        "exam_id": "exam-1",
                        "title": "Systems",
                        "availability": "upcoming",
                    }
                ],
                "total": 1,
                "page": 1,
                "page_size": 100,
            }
        if path.endswith("/exams/completed?page=1&page_size=100"):
            return {"items": [], "total": 0, "page": 1, "page_size": 100}
        if path.endswith("/exams?page=1&page_size=100&availability=active"):
            return {"items": [], "total": 0, "page": 1, "page_size": 100}
        raise AssertionError(f"Unexpected request: {method} {path}")

    monkeypatch.setattr(student_service, "request", fake_request)

    async def exercise():
        dashboard = await student_service.get_dashboard()
        activity = await student_service.list_activity()
        upcoming = await student_service.list_dashboard_upcoming()
        details = await student_service.get_exam("exam-1")
        upcoming_list = await student_service.list_upcoming("systems")
        completed = await student_service.list_completed()
        active = await student_service.list_exams(availability="active")
        return dashboard, activity, upcoming, details, upcoming_list, completed, active

    (
        dashboard,
        activity,
        upcoming,
        details,
        upcoming_list,
        completed,
        active,
    ) = asyncio.run(exercise())

    assert dashboard["upcoming"] == 1
    assert dashboard["average"] is None
    assert activity[0]["summary"] == "Attempt submitted"
    assert upcoming == []
    assert details["id"] == "exam-1"
    assert upcoming_list[0]["availability"] == "upcoming"
    assert completed == active == []
    assert [call[1].split("?")[0] for call in calls] == [
        "/api/v1/student/dashboard",
        "/api/v1/student/dashboard/activity",
        "/api/v1/student/dashboard/upcoming-exams",
        "/api/v1/student/exams/exam-1",
        "/api/v1/student/exams/upcoming",
        "/api/v1/student/exams/completed",
        "/api/v1/student/exams",
    ]


def test_attempt_resume_answer_save_submit_and_result_contract(monkeypatch):
    calls = []

    async def fake_request(method, path, data=None, **_kwargs):
        calls.append((method, path, data))
        if method == "POST" and path.endswith("/exams/exam-1/attempts"):
            return {"id": "attempt-1"}
        if method == "GET" and path.endswith("/attempts/attempt-1"):
            return {
                "id": "attempt-1",
                "remaining_seconds": 900,
                "questions": [
                    {
                        "question_id": "question-1",
                        "position": 1,
                        "question_text": "Choose one",
                        "marks": 2,
                        "options": [{"id": "option-1", "option_text": "A"}],
                    }
                ],
            }
        if method == "GET" and path.endswith("/attempts/attempt-1/answers"):
            return [
                {
                    "question_id": "question-1",
                    "answered": True,
                    "selected_option_id": "option-1",
                    "answer_text": None,
                }
            ]
        if method == "GET" and path.endswith("/attempt-1/result"):
            return {
                "result_id": "result-1",
                "attempt_id": "attempt-1",
                "obtained_marks": None,
                "total_marks": 2,
                "percentage": None,
                "passed": None,
                "grading_status": "pending",
                "publication_status": "pending",
                "answer_review_available": False,
                "questions": [],
            }
        if method == "GET" and path.endswith("/student/results/result-1"):
            return {
                "result_id": "result-1",
                "attempt_id": "attempt-1",
                "obtained_marks": 2,
                "total_marks": 2,
                "percentage": "100.00",
                "passed": True,
                "grading_status": "complete",
                "publication_status": "published",
                "answer_review_available": True,
                "questions": [],
            }
        return {}

    monkeypatch.setattr(attempt_service, "request", fake_request)

    async def exercise():
        attempt = await attempt_service.start_attempt("exam-1")
        await attempt_service.save_answer("attempt-1", "question-1", option_id="option-1")
        await attempt_service.save_answer("attempt-1", "question-2", text="response")
        await attempt_service.submit_attempt("attempt-1")
        by_attempt = await attempt_service.get_result("attempt-1")
        by_result = await attempt_service.get_result_by_id("result-1")
        return attempt, by_attempt, by_result

    attempt, by_attempt, by_result = asyncio.run(exercise())

    assert attempt["seconds"] == 900
    assert attempt["questions"][0]["selected_option_id"] == "option-1"
    assert attempt["questions"][0]["options"][0]["text"] == "A"
    assert by_attempt["pending"] is True
    assert by_result["percent"] == "100.00"
    assert by_result["answer_review_available"] is True
    assert calls[0][:2] == ("POST", "/api/v1/exams/exam-1/attempts")
    assert calls[1][:2] == ("GET", "/api/v1/attempts/attempt-1")
    assert calls[2][:2] == ("GET", "/api/v1/attempts/attempt-1/answers")
    assert calls[3] == (
        "PUT",
        "/api/v1/attempts/attempt-1/answers/question-1",
        {"selected_option_id": "option-1"},
    )
    assert calls[4] == (
        "PUT",
        "/api/v1/attempts/attempt-1/answers/question-2",
        {"answer_text": "response"},
    )
    assert calls[5][:2] == ("POST", "/api/v1/attempts/attempt-1/submit")
    assert calls[6][:2] == ("GET", "/api/v1/attempts/attempt-1/result")
    assert calls[7][:2] == ("GET", "/api/v1/student/results/result-1")


def test_results_and_performance_endpoint_paths(monkeypatch):
    calls = []

    async def fake_request(_method, path, **_kwargs):
        calls.append(path)
        if path == "/api/v1/student/performance":
            return {"total_exams_attempted": 0}
        return {"items": [], "total": 0, "page": 1, "page_size": 100}

    monkeypatch.setattr(result_service, "request", fake_request)

    async def exercise():
        results = await result_service.list_results()
        performance = await result_service.performance()
        history = await result_service.performance_history()
        topics = await result_service.performance_topics()
        return results, performance, history, topics

    results, performance, history, topics = asyncio.run(exercise())

    assert results == history == topics == []
    assert performance["total_exams_attempted"] == 0
    assert calls == [
        "/api/v1/student/results?page=1&page_size=100",
        "/api/v1/student/performance",
        "/api/v1/student/performance/history?page=1&page_size=100",
        "/api/v1/student/performance/topics?page=1&page_size=100",
    ]
