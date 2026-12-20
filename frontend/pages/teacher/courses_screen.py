# courses_screen.py: create and manage courses, loaded from the server (GET /api/v1/courses).

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import screen, title
from frontend.services import course_service
from frontend.services.api import ApiError


def course_row(course):
    details = " · ".join(part for part in (course["code"], course["level"], course["year"]) if part)
    if not course["active"]:
        details += " · inactive"
    return card(ft.Row([ft.Icon(ft.Icons.SCHOOL, color=ft.Colors.TEAL),
                        ft.Column([ft.Text(course["name"], weight=ft.FontWeight.BOLD),
                                   ft.Text(details, size=12, color=GREY)],
                                  spacing=0, expand=True),
                        ft.OutlinedButton("Manage")]), padding=16)


def courses_screen(page):
    message, say = banner(page)  # red message box for errors
    status = ft.Text("", color=GREY)
    spinner = ft.ProgressRing(width=18, height=18, visible=False)
    course_list = ft.Column(spacing=12)

    name_field = ft.TextField(label="Course name", expand=True)
    code_field = ft.TextField(label="Course code", width=160)
    level_field = ft.TextField(label="Level (for example Undergraduate)", width=240)
    year_field = ft.TextField(label="Academic year", width=160, hint_text="2026")
    create_button = ft.FilledButton("Create course", icon=ft.Icons.ADD)

    # ---------- loading ----------
    async def load():
        spinner.visible, message.visible = True, False
        status.value = "Loading your courses..."
        page.update()
        problem = None
        try:
            courses = await course_service.list_courses()
        except ApiError as error:
            problem = str(error)
        spinner.visible = False

        if problem:
            status.value = ""
            say("error", problem)
            return
        course_list.controls = [course_row(c) for c in courses]
        status.value = f"{len(courses)} courses" if courses else "You have no courses yet. Create one above."
        page.update()

    # ---------- creating ----------
    async def create():
        name, code = name_field.value.strip(), code_field.value.strip()
        if not name or not code:
            say("error", "Please enter a course name and a course code.")
            return
        create_button.disabled, message.visible = True, False
        page.update()
        problem = None
        try:
            await course_service.create_course(code, name, level=level_field.value.strip(),
                                               year=year_field.value.strip())
        except ApiError as error:
            problem = str(error)
        create_button.disabled = False
        if problem:
            say("error", problem)
            return
        for field in (name_field, code_field, level_field, year_field):
            field.value = ""
        await load()  # show the new course in the list

    create_button.on_click = create

    page.run_task(load)  # starts loading as soon as the screen is on the page
    return screen(
        ft.Row([title("Courses", "Create and manage your courses."), ft.Container(expand=True), spinner,
                ft.IconButton(ft.Icons.REFRESH, tooltip="Reload", on_click=lambda e: page.run_task(load))]),
        message,
        card(ft.Column([ft.Text("New course", weight=ft.FontWeight.BOLD),
                        ft.Row([name_field, code_field], spacing=12),
                        ft.Row([level_field, year_field, ft.Container(expand=True), create_button], spacing=12)],
                       spacing=12), padding=20),
        status,
        course_list)