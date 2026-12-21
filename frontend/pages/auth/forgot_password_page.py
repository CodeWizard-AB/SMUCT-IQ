# forgot_password_page.py: reset a forgotten password in two steps.
#   Step 1: POST /auth/forgot-password  (we email a reset token)
#   Step 2: POST /auth/reset-password   (paste the token and choose a new password)

import flet as ft

from frontend.components.ui import GREY, banner, brand, card, password_box
from frontend.services import auth_service as auth
from frontend.services.api import ApiError


def forgot_password_page(page, go, email=""):
    message, say = banner(page)
    email_field = ft.TextField(label="Email", prefix_icon=ft.Icons.EMAIL, value=email, autofocus=True)
    send_button = ft.FilledButton("Send reset email", icon=ft.Icons.SEND)
    token_field = ft.TextField(label="Token from the email", prefix_icon=ft.Icons.KEY)
    new_password = password_box("New password (8+ characters)")
    confirm = password_box("Confirm new password")
    reset_button = ft.FilledButton("Change password", icon=ft.Icons.LOCK_RESET)

    step1 = ft.Column([ft.Text("Enter your email and we will send you a reset token.", color=GREY),
                       email_field, send_button,
                       ft.TextButton("I already have a token", on_click=lambda e: show_step2())],
                      spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    step2 = ft.Column([ft.Text("Paste the token from the email and choose a new password.", color=GREY),
                       token_field, new_password, confirm, reset_button],
                      spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, visible=False)

    def show_step2():
        step1.visible, step2.visible = False, True
        page.update()

    async def send():
        if not email_field.value.strip():
            say("error", "Enter your email.")
            return
        send_button.disabled = True
        message.visible = False
        page.update()
        problem, text = None, ""
        try:
            text = await auth.forgot_password(email_field.value.strip())
        except ApiError as error:
            problem = str(error)
        send_button.disabled = False
        if problem:
            say("error", problem)
            return
        show_step2()
        say("success", (text + " " if text else "") + "Paste the token from the email below.")

    async def reset():
        if not token_field.value.strip():
            say("error", "Paste the token from the email.")
            return
        if len(new_password.value) < 8:
            say("error", "The new password needs at least 8 characters.")
            return
        if new_password.value != confirm.value:
            say("error", "The two passwords do not match.")
            return
        reset_button.disabled = True
        message.visible = False
        page.update()
        problem = None
        try:
            await auth.reset_password(token_field.value.strip(), new_password.value)
        except ApiError as error:
            problem = str(error)
        reset_button.disabled = False
        if problem:
            say("error", problem)
            return
        go("login", email=email_field.value.strip(), notice="Password changed. Log in with your new password.")

    send_button.on_click = send
    email_field.on_submit = send
    reset_button.on_click = reset
    return ft.Container(width=420, content=ft.Column([
        ft.Container(height=24), brand(), message,
        card(ft.Column([ft.Text("Forgot your password?", size=24, weight=ft.FontWeight.BOLD), step1, step2,
                        ft.TextButton("Back to log in", on_click=lambda e: go("login"))],
                       spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)),
    ], spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))
