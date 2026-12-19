# student_dashboard_page.py: what a STUDENT sees after logging in.

import flet as ft

from frontend.components.dashboard import coming_soon, dashboard_layout, profile_screen
from frontend.components.quiz_workspace import quiz_workspace
from frontend.services import session


def student_dashboard_page(page, go):
    user = session.user
    return dashboard_layout(page, go, user, [
        ("Generate quiz", ft.Icons.AUTO_AWESOME, lambda: quiz_workspace(page)),
        ("My quizzes", ft.Icons.QUIZ, lambda: coming_soon("My quizzes")),
        ("Profile", ft.Icons.PERSON, lambda: profile_screen(page, go, user)),
    ])
