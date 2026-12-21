# teacher_dashboard_page.py: what a TEACHER sees after logging in.
# Each menu item opens one screen (see the other files in this folder).

import flet as ft

from frontend.components.dashboard import dashboard_layout, profile_screen
from frontend.pages.teacher.ai_generate_screen import ai_generate_screen
from frontend.pages.teacher.courses_screen import courses_screen
from frontend.pages.teacher.create_question_screen import create_question_screen
from frontend.pages.teacher.exams_screen import create_exam_screen, exams_screen
from frontend.pages.teacher.overview_screen import overview_screen
from frontend.pages.teacher.question_bank_screen import question_bank_screen
from frontend.services import session


def teacher_dashboard_page(page, go):
    user = session.user
    nav = {}  # lets a screen open another screen, such as Exams opening the results of one exam
    return dashboard_layout(page, go, user, [
        ("Overview", ft.Icons.DASHBOARD, lambda: overview_screen(page, {
            "generate_questions": lambda: nav["open"](ai_generate_screen(page)),
            "create_exam": lambda: nav["open"](create_exam_screen(page)),
        })),
        ("Courses", ft.Icons.SCHOOL, lambda: courses_screen(page)),
        ("Question bank", ft.Icons.LIBRARY_BOOKS, lambda: question_bank_screen(page)),
        ("Create question", ft.Icons.EDIT_NOTE, lambda: create_question_screen(page)),
        ("AI generate", ft.Icons.AUTO_AWESOME, lambda: ai_generate_screen(page)),
        ("Create exam", ft.Icons.ADD_CIRCLE, lambda: create_exam_screen(page)),
        ("Exams", ft.Icons.ASSIGNMENT, lambda: exams_screen(page, nav)),
        ("Profile", ft.Icons.PERSON, lambda: profile_screen(page, go, user)),
    ], nav=nav)