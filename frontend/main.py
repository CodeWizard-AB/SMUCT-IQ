# main.py: starts the app and switches between the pages.
# Run it from the PROJECT folder (the one that contains "frontend"):
#     uv run python -m frontend.main
# or:  uv run flet run frontend/main.py

import sys
from pathlib import Path

# makes "from frontend...." imports work however the file is started
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft  # noqa: E402

from frontend.components.ui import TEAL  # noqa: E402
from frontend.pages.auth.forgot_password_page import forgot_password_page  # noqa: E402
from frontend.pages.auth.login_page import login_page  # noqa: E402
from frontend.pages.auth.register_page import register_page  # noqa: E402
from frontend.pages.student.student_dashboard_page import student_dashboard_page  # noqa: E402
from frontend.pages.teacher.teacher_dashboard_page import teacher_dashboard_page  # noqa: E402
from frontend.services import session  # noqa: E402

PAGES = {
    "login": login_page,
    "register": register_page,
    "forgot": forgot_password_page,
    "student_dashboard": student_dashboard_page,
    "teacher_dashboard": teacher_dashboard_page,
}


def main(page: ft.Page):
    page.title = "SMUCT IQ"
    page.theme = ft.Theme(color_scheme_seed=TEAL)
    page.bgcolor = ft.Colors.SURFACE_CONTAINER_LOW  # a soft tint behind the white cards
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

    def go(name, **options):  # show another page: go("login"), go("dashboard")
        if name == "dashboard":  # "dashboard" means: the one that matches the user's role
            name = "teacher_dashboard" if session.user["role"] == "teacher" else "student_dashboard"
        page.controls.clear()
        page.services.clear()
        if name.endswith("_dashboard"):  # dashboards fill the whole window
            page.padding, page.scroll = 0, None
        else:
            page.padding, page.scroll = 24, ft.ScrollMode.AUTO
        page.add(PAGES[name](page, go, **options))

    go("login")


ft.run(main)
