# teacher_dashboard_page.py: what a TEACHER sees after logging in.

import flet as ft

from frontend.components.dashboard import coming_soon, dashboard_layout, profile_screen
from frontend.components.quiz_workspace import quiz_workspace
from frontend.services import session


def teacher_dashboard_page(page, go):
    user = session.user
    return dashboard_layout(page, go, user, [
        ("Generate quiz", ft.Icons.AUTO_AWESOME, lambda: quiz_workspace(page)),
        ("My quizzes", ft.Icons.QUIZ, lambda: coming_soon("My quizzes")),
        ("Student results", ft.Icons.BAR_CHART, lambda: coming_soon("Student results")),
        ("Profile", ft.Icons.PERSON, lambda: profile_screen(page, go, user)),
    ])
