# login_page.py: the Login page.  Uses POST /api/v1/auth/login.

import flet as ft

from frontend.components.ui import GREY, banner, brand, card, password_box
from frontend.services import auth_service as auth
from frontend.services.api import ApiError


def login_page(page, go, email="", notice=None):
    message, say = banner(page)  # the red message box

    email_field = ft.TextField(label="Email", prefix_icon=ft.Icons.EMAIL,
                               value=email, autofocus=True)
    password_field = password_box("Password")
    login_button = ft.FilledButton("Log in", icon=ft.Icons.LOGIN)

    # "async" and "await" let the window keep working while we wait for the server.
    async def do_login():
        email = email_field.value.strip()
        password = password_field.value
        if not email or not password:
            say("error", "Enter your email and password.")
            return

        login_button.disabled = True  # no double clicks while we wait
        page.update()
        problem = None
        try:
            await auth.login(email, password)
            await auth.me()  # who are we? (name, email and role for the dashboard)
        except ApiError as error:
            problem = str(error)
        login_button.disabled = False

        if problem:
            say("error", problem)
            return
        go("dashboard")

    def open_register():
        go("register")

    login_button.on_click = do_login
    password_field.on_submit = do_login  # pressing Enter also logs in

    if notice:  # for example "Account created." after registering
        say("success", notice)

    return ft.Container(width=420, content=ft.Column([
        ft.Container(height=24),
        brand(),
        message,
        card(ft.Column([
            ft.Text("Welcome back", size=24, weight=ft.FontWeight.BOLD),
            ft.Text("Log in to continue.", color=GREY),
            email_field,
            password_field,
            login_button,
            ft.TextButton("New here? Create an account", on_click=open_register),
        ], spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)),
    ], spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))
