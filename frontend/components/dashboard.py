# dashboard.py: the frame both dashboards share: a menu on the left, a screen on the right.

import flet as ft

from frontend.components.ui import GREY, TEAL, banner, card, role_chip
from frontend.services import auth_service as auth
from frontend.services.api import ApiError


def coming_soon(name):  # a placeholder screen for menu items we have not built yet
    return ft.Column([ft.Text(name, size=28, weight=ft.FontWeight.BOLD),
                      card(ft.Text("Coming soon.", color=GREY))], spacing=16)


def profile_screen(page, go, user):  # real data from GET /me
    message, say = banner(page)
    all_button = ft.OutlinedButton("Log out of all devices", icon=ft.Icons.DEVICES)

    async def log_out_everywhere():
        all_button.disabled = True
        page.update()
        problem = None
        try:
            await auth.logout_all()
        except ApiError as error:
            problem = str(error)
        all_button.disabled = False
        if problem:
            say("error", problem)
            return
        go("login", notice="You were logged out on every device.")

    all_button.on_click = log_out_everywhere
    return ft.Column([
        ft.Text("Profile", size=28, weight=ft.FontWeight.BOLD), message,
        card(ft.Column([ft.Row([ft.Text("Name", color=GREY, width=80), ft.Text(user["name"])]),
                        ft.Row([ft.Text("Email", color=GREY, width=80), ft.Text(user["email"])]),
                        ft.Row([ft.Text("Role", color=GREY, width=80), role_chip(user["role"])]),
                        ft.Container(height=6), all_button], spacing=12))], spacing=16)


def dashboard_layout(page, go, user, menu, nav=None):
    """menu is a list of (label, icon, screen). A screen is a function that returns a control.

    nav (optional) is an empty dict that we fill in so a screen can open another screen:
        nav["open"](control)      show this control on the right-hand side
        nav["on_leave"](function) run this function when the user leaves the current screen"""
    content = ft.Container(expand=True, padding=28, bgcolor=ft.Colors.SURFACE_CONTAINER_LOW)
    buttons = []
    leave_callbacks = []

    def replace(control):  # put a new screen on the right (after telling the old one it is leaving)
        for callback in leave_callbacks:
            callback()
        leave_callbacks.clear()
        content.content = control

    def open_screen(control):
        replace(control)
        page.update()

    if nav is not None:
        nav["open"] = open_screen
        nav["on_leave"] = leave_callbacks.append

    def show(index):  # swap the right-hand side and highlight the chosen menu item
        replace(menu[index][2]())
        for i, button in enumerate(buttons):
            icon, label = button.content.controls
            selected = i == index
            button.bgcolor = ft.Colors.with_opacity(0.14, TEAL) if selected else None
            icon.color = TEAL if selected else GREY
            label.color = TEAL if selected else None
            label.weight = ft.FontWeight.BOLD if selected else ft.FontWeight.NORMAL
        page.update()

    for i, (label, icon, _) in enumerate(menu):
        buttons.append(ft.Container(
            ft.Row([ft.Icon(icon, color=GREY), ft.Text(label)], spacing=14),
            padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            border_radius=12, ink=True, on_click=lambda e, i=i: show(i)))

    async def log_out():
        await auth.logout()
        go("login")

    sidebar = ft.Container(width=250, padding=16, bgcolor=ft.Colors.SURFACE,
                           content=ft.Column([
                               ft.Row([ft.Icon(ft.Icons.AUTO_AWESOME, color=TEAL, size=26),
                                       ft.Text("SMUCT IQ", size=22, weight=ft.FontWeight.BOLD)], spacing=8),
                               role_chip(user["role"]),
                               ft.Container(height=8),
                               *buttons,
                               ft.Container(expand=True),
                               ft.Divider(height=1),
                               ft.Row([ft.CircleAvatar(content=ft.Text(user["name"][:1].upper()), radius=16,
                                                       bgcolor=ft.Colors.with_opacity(0.15, TEAL)),
                                       ft.Text(user["name"], expand=True)], spacing=10),
                               ft.OutlinedButton("Log out", icon=ft.Icons.LOGOUT, on_click=log_out),
                           ], spacing=4))

    show(0)
    return ft.Container(expand=True, content=ft.Row(
        [sidebar, ft.VerticalDivider(width=1), content], spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.STRETCH))