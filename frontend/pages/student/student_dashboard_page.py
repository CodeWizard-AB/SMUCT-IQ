# student_dashboard_page.py: what a STUDENT sees after logging in.
#
# The flow:  Available exams -> Instructions -> Starting -> Quiz -> Results      (and Exam history -> Results)
# Each screen is in its own file. This file only connects them together.

import flet as ft

from frontend.components.dashboard import dashboard_layout, profile_screen
from frontend.pages.student.exams_screen import exams_screen, instructions_screen
from frontend.pages.student.overview_screen import overview_screen
from frontend.pages.student.quiz_screen import quiz_screen, starting_screen
from frontend.pages.student.results_screen import attempt_result_screen, history_screen, results_screen
from frontend.services import session


def student_dashboard_page(page, go):
    user = session.user
    nav = {}  # the layout fills this in so we can open screens from inside other screens

    def show_exams():
        return exams_screen(page, open_instructions)

    def open_instructions(exam):
        nav["open"](instructions_screen(page, exam, start_exam, lambda: nav["open"](show_exams())))

    def start_exam(exam):  # asks the server to start the attempt, then opens the quiz
        nav["open"](starting_screen(page, exam, open_quiz, lambda: nav["open"](show_exams())))

    def open_quiz(exam, attempt):
        nav["open"](quiz_screen(page, nav, exam, attempt, show_results))

    def show_results(exam, attempt, notice=None):  # after submitting
        nav["open"](attempt_result_screen(page, attempt["id"], str(exam.get("title", "Exam")),
                                          lambda: nav["open"](show_exams()), notice))

    def show_history():
        return history_screen(view_old_attempt)

    def view_old_attempt(exam, answers):  # the history is still sample data
        nav["open"](results_screen(page, exam, answers, lambda: nav["open"](show_history()),
                                   back_label="Back to history"))

    return dashboard_layout(page, go, user, [
        ("Dashboard", ft.Icons.DASHBOARD, lambda: overview_screen(page, open_instructions)),
        ("Available exams", ft.Icons.ASSIGNMENT, show_exams),
        ("Exam history", ft.Icons.HISTORY, show_history),
        ("Profile", ft.Icons.PERSON, lambda: profile_screen(page, go, user)),
    ], nav)