# register_page.py: the Registration page.  Uses POST /api/v1/auth/register.

import flet as ft

from frontend.components.ui import GREY, banner, brand, card, password_box, role_picker
from frontend.services import auth_service as auth
from frontend.services.api import ApiError

MIN_PASSWORD = 8  # shortest password the page accepts (match the back end's rule)


def looks_like_email(text):  # very simple check: something@something.something
    name, _, domain = text.partition("@")
    return bool(name) and "." in domain


def register_page(page, go):
    message, say = banner(page)  # the red message box

    picker = role_picker()  # Student / Teacher buttons
    name_field = ft.TextField(label="Full name", prefix_icon=ft.Icons.PERSON, autofocus=True)
    email_field = ft.TextField(label="Email", prefix_icon=ft.Icons.EMAIL)
    password_field = password_box(f"Password ({MIN_PASSWORD}+ characters)")
    confirm_field = password_box("Confirm password")
    register_button = ft.FilledButton("Create account", icon=ft.Icons.PERSON_ADD)

    async def do_register():
        name = name_field.value.strip()
        email = email_field.value.strip()
        password = password_field.value
        problem = None
        if not name or not email or not password:
            problem = "Fill in every box."
        elif not looks_like_email(email):
            problem = "That email does not look right."
        elif len(password) < MIN_PASSWORD:
            problem = f"The password needs at least {MIN_PASSWORD} characters."
        elif password != confirm_field.value:
            problem = "The two passwords do not match."
        else:
            register_button.disabled = True  # no double clicks while we wait
            page.update()
            try:
                await auth.register(name, email, password, picker.selected[0])
            except ApiError as error:
                problem = str(error)
            register_button.disabled = False

        if problem:
            say("error", problem)
            return
        go("login", email=email,
           notice="Account created. Open the verification link we emailed you, then log in.")

    def open_login():
        go("login")

    register_button.on_click = do_register
    confirm_field.on_submit = do_register  # pressing Enter also works

    return ft.Container(width=420, content=ft.Column([
        ft.Container(height=24),
        brand(),
        message,
        card(ft.Column([
            ft.Text("Create your account", size=24, weight=ft.FontWeight.BOLD),
            ft.Text("It only takes a few seconds.", color=GREY),
            ft.Text("I am a", size=12, color=GREY),
            picker,
            name_field,
            email_field,
            password_field,
            confirm_field,
            register_button,
            ft.TextButton("Already have an account? Log in", on_click=open_login),
        ], spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)),
    ], spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))
