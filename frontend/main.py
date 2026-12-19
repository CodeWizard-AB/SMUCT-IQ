# main.py: starts the app and switches between the pages.
# Run it from the PROJECT folder (the one that contains "frontend"):
#     uv run python -m frontend.main
# or:  uv run flet run frontend/main.py

import sys
from pathlib import Path

# makes "from frontend...." imports work however the file is started
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft  # noqa: E402

from frontend.components.ui import GREY, TEAL, brand, card  # noqa: E402
from frontend.pages.auth.login_page import login_page  # noqa: E402
from frontend.pages.auth.register_page import register_page  # noqa: E402
from frontend.services import session  # noqa: E402


def logged_in_page(page, go):
    """TEMPORARY screen shown after a good login. The dashboard replaces it later."""
    def log_out():
        session.clear()
        go("login")

    return ft.Container(width=420, content=ft.Column([
        ft.Container(height=24), brand(),
        card(ft.Column([
            ft.Icon(ft.Icons.CHECK_CIRCLE, color=ft.Colors.GREEN, size=48),
            ft.Text("You are logged in", size=22, weight=ft.FontWeight.BOLD),
            ft.Text("The dashboard comes next.", color=GREY),
            ft.OutlinedButton("Log out", on_click=log_out),
        ], spacing=12, horizontal_alignment=ft.CrossAxisAlignment.CENTER)),
    ], spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))


PAGES = {"login": login_page, "register": register_page, "logged_in": logged_in_page}


def main(page: ft.Page):
    page.title = "SMUCT IQ"
    page.theme = ft.Theme(color_scheme_seed=TEAL)
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.padding = 24
    page.scroll = ft.ScrollMode.AUTO

    def go(name, **options):  # show another page: go("login")
        page.controls.clear()
        page.add(PAGES[name](page, go, **options))

    go("login")


ft.run(main)
