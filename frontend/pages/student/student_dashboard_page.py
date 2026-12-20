# student_dashboard_page.py: what a STUDENT sees after logging in.
#
# The flow:  Available exams -> Instructions -> Quiz -> Results      (and Exam history -> Results)
# Each screen is in its own file. This file only connects them together.

import flet as ft

from frontend.components.dashboard import dashboard_layout, profile_screen
from frontend.pages.student.exams_screen import exams_screen, instructions_screen
from frontend.pages.student.overview_screen import overview_screen
from frontend.pages.student.quiz_screen import quiz_screen
from frontend.pages.student.results_screen import history_screen, results_screen
from frontend.services import session


def student_dashboard_page(page, go):
    user = session.user
    nav = {}  # the layout fills this in so we can open screens from inside other screens

    def show_exams():
        return exams_screen(open_instructions)

    def open_instructions(exam):
        nav["open"](instructions_screen(page, exam, start_exam, lambda: nav["open"](show_exams())))

    def start_exam(exam):
        nav["open"](quiz_screen(page, nav, exam, show_results))

    def show_results(exam, answers, notice=None):  # after submitting
        nav["open"](results_screen(page, exam, answers, lambda: nav["open"](show_exams()), notice))

    def show_history():
        return history_screen(view_old_attempt)

    def view_old_attempt(exam, answers):
        nav["open"](results_screen(page, exam, answers, lambda: nav["open"](show_history()),
                                   back_label="Back to history"))

    return dashboard_layout(page, go, user, [
        ("Dashboard", ft.Icons.DASHBOARD, lambda: overview_screen(open_instructions)),
        ("Available exams", ft.Icons.ASSIGNMENT, show_exams),
        ("Exam history", ft.Icons.HISTORY, show_history),
        ("Profile", ft.Icons.PERSON, lambda: profile_screen(page, go, user)),
    ], nav)
