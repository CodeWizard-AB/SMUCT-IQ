# student_dashboard_page.py: what a STUDENT sees after logging in.
#
# The flow:  Available exams -> Instructions -> Starting -> Quiz -> Results      (and Exam history -> Results)
# Each screen is in its own file. This file only connects them together.

import flet as ft

from frontend.components.dashboard import dashboard_layout, profile_screen
from frontend.components.ui import banner, card
from frontend.components.widgets import screen, title
from frontend.pages.student.exams_screen import exams_screen, instructions_screen
from frontend.pages.student.overview_screen import overview_screen
from frontend.pages.student.performance_screen import performance_screen
from frontend.pages.student.quiz_screen import quiz_screen, starting_screen
from frontend.pages.student.results_screen import attempt_result_screen, history_screen
from frontend.services import session, student_service
from frontend.services.api import ApiError


def student_dashboard_page(page, go):
    user = session.user
    nav = {}  # the layout fills this in so we can open screens from inside other screens

    def show_exams():
        return exams_screen(page, open_instructions, view_completed_attempt)

    def open_instructions(exam):
        message, say = banner(page)

        async def load_details():
            try:
                details = await student_service.get_exam(exam["id"])
            except ApiError as error:
                say("error", str(error))
                content.controls = [
                    title(exam["title"], "This exam is no longer available."),
                    message,
                    card(ft.Text("Return to the exam list and refresh to see current availability.")),
                    ft.OutlinedButton(
                        "Back to exams",
                        on_click=lambda e: nav["open"](show_exams()),
                    ),
                ]
                page.update()
                return
            nav["open"](
                instructions_screen(
                    page,
                    details,
                    start_exam,
                    lambda: nav["open"](show_exams()),
                )
            )

        content = screen(
            title(exam["title"], "Loading exam details..."),
            message,
            ft.ProgressRing(),
        )
        nav["open"](content)
        page.run_task(load_details)

    def start_exam(exam):  # asks the server to start the attempt, then opens the quiz
        nav["open"](starting_screen(page, exam, open_quiz, lambda: nav["open"](show_exams())))

    def open_quiz(exam, attempt):
        nav["open"](quiz_screen(page, nav, exam, attempt, show_results))

    def show_results(exam, attempt, notice=None):  # after submitting
        nav["open"](attempt_result_screen(page, attempt["id"], str(exam.get("title", "Exam")),
                                          lambda: nav["open"](show_exams()), notice))

    def show_history():
        return history_screen(page, view_result)

    def view_result(result_id, attempt_id, exam_title):
        nav["open"](
            attempt_result_screen(
                page,
                attempt_id,
                exam_title,
                lambda: nav["open"](show_history()),
                back_label="Back to history",
                result_id=result_id,
            )
        )

    def view_completed_attempt(attempt_id, exam_title):
        nav["open"](
            attempt_result_screen(
                page,
                attempt_id,
                exam_title,
                lambda: nav["open"](show_exams()),
                back_label="Back to exams",
            )
        )

    return dashboard_layout(page, go, user, [
        ("Dashboard", ft.Icons.DASHBOARD, lambda: overview_screen(page, open_instructions)),
        ("Available exams", ft.Icons.ASSIGNMENT, show_exams),
        ("Exam history", ft.Icons.HISTORY, show_history),
        ("Performance", ft.Icons.TRENDING_UP, lambda: performance_screen(page)),
        ("Profile", ft.Icons.PERSON, lambda: profile_screen(page, go, user)),
    ], nav)
