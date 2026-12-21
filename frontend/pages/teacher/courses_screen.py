# courses_screen.py: create, edit and delete courses (loaded from the server).

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, screen, title
from frontend.services import course_service
from frontend.services.api import ApiError


def courses_screen(page):
    message, say = banner(page)
    rows = ft.Column(spacing=12)
    status = ft.Text("", color=GREY)
    search = ft.TextField(
        label="Search courses",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        on_submit=lambda e: page.run_task(load),
    )
    active_filter = ft.Dropdown(
        label="Course status",
        value="all",
        width=180,
        options=[
            ft.DropdownOption(key="all", text="All courses"),
            ft.DropdownOption(key="active", text="Active"),
            ft.DropdownOption(key="inactive", text="Inactive"),
        ],
    )

    # ---------- the "new course" form ----------
    name = ft.TextField(label="Course name", expand=True)
    code = ft.TextField(label="Course code", width=160)
    level = ft.TextField(label="Level", width=160)
    year = ft.TextField(label="Academic year", width=160)
    create_button = ft.FilledButton("Create course", icon=ft.Icons.ADD)

    async def load():
        status.value = "Loading..."
        page.update()
        try:
            courses = await course_service.list_courses(
                search.value or "",
                is_active=(
                    None
                    if active_filter.value == "all"
                    else active_filter.value == "active"
                ),
            )
        except ApiError as error:
            status.value = ""
            say("error", str(error))
            return
        rows.controls = [course_card(c) for c in courses] or [
            ft.Text("No matching courses. Adjust the search or filters.", color=GREY)
        ]
        status.value = f"{len(courses)} course" + ("" if len(courses) == 1 else "s")
        page.update()

    async def create():
        if not name.value.strip() or not code.value.strip():
            say("error", "Enter a course name and a course code.")
            return
        create_button.disabled = True
        page.update()
        problem = None
        try:
            await course_service.create_course(code.value.strip(), name.value.strip(),
                                               level=level.value.strip(), year=year.value.strip())
        except ApiError as error:
            problem = str(error)
        create_button.disabled = False
        if problem:
            say("error", problem)
            return
        message.visible = False
        name.value = code.value = level.value = year.value = ""
        await load()

    create_button.on_click = create
    active_filter.on_select = lambda e: page.run_task(load)

    # ---------- one course: details, Manage (edit form) and Delete ----------
    def course_card(course):
        edit_name = ft.TextField(label="Course name", value=course["name"], expand=True)
        edit_code = ft.TextField(label="Course code", value=course["code"], width=160)
        edit_level = ft.TextField(label="Level", value=course["level"], width=160)
        edit_year = ft.TextField(label="Academic year", value=course["year"], width=160)
        edit_description = ft.TextField(label="Description", value=course["description"],
                                        multiline=True, min_lines=2, max_lines=4)
        active = ft.Switch(label="Active", value=course["active"])
        save_button = ft.FilledButton("Save changes", icon=ft.Icons.SAVE)
        panel = ft.Column([ft.Divider(),
                           ft.Row([edit_name, edit_code], spacing=12),
                           ft.Row([edit_level, edit_year], spacing=12),
                           edit_description, active,
                           ft.Row([save_button], alignment=ft.MainAxisAlignment.END)],
                          spacing=12, visible=False)

        manage_button = ft.OutlinedButton("Manage", icon=ft.Icons.EDIT)
        delete_button = ft.TextButton("Delete", icon=ft.Icons.DELETE)
        sure = ft.Row([ft.Text("Delete this course?", color=ft.Colors.ERROR),
                       ft.FilledButton("Yes, delete"), ft.TextButton("Cancel")], visible=False, spacing=8)

        async def toggle():  # refresh details before opening the edit form
            if panel.visible:
                panel.visible = False
                page.update()
                return
            manage_button.disabled = True
            page.update()
            try:
                details = await course_service.get_course(course["id"])
            except ApiError as error:
                manage_button.disabled = False
                say("error", str(error))
                return
            manage_button.disabled = False
            edit_name.value = details["name"]
            edit_code.value = details["code"]
            edit_level.value = details["level"]
            edit_year.value = details["year"]
            edit_description.value = details["description"]
            active.value = details["active"]
            panel.visible = True
            page.update()

        def ask():  # first click on Delete: ask to confirm
            delete_button.visible, sure.visible = False, True
            page.update()

        def cancel():
            delete_button.visible, sure.visible = True, False
            page.update()

        async def save():
            if not edit_name.value.strip() or not edit_code.value.strip():
                say("error", "A course needs a name and a code.")
                return
            save_button.disabled = True
            page.update()
            problem = None
            try:
                await course_service.update_course(
                    course["id"], edit_code.value.strip(), edit_name.value.strip(), edit_description.value.strip(),
                    edit_level.value.strip(), edit_year.value.strip(), active.value)
            except ApiError as error:
                problem = str(error)
            save_button.disabled = False
            if problem:
                say("error", problem)
                return
            message.visible = False
            await load()

        async def delete():
            problem = None
            try:
                await course_service.delete_course(course["id"])
            except ApiError as error:
                problem = str(error)
            if problem:
                cancel()
                say("error", problem)
                return
            message.visible = False
            await load()

        manage_button.on_click = lambda e: page.run_task(toggle)
        delete_button.on_click = ask
        sure.controls[1].on_click = delete
        sure.controls[2].on_click = cancel
        save_button.on_click = save

        details = " · ".join(part for part in (course["code"], course["level"], course["year"]) if part)
        return card(ft.Column([
            ft.Row([ft.Icon(ft.Icons.SCHOOL, color=ft.Colors.TEAL),
                    ft.Column([ft.Row([ft.Text(course["name"], weight=ft.FontWeight.BOLD),
                                       *([] if course["active"] else [chip("Inactive", ft.Colors.GREY)])], spacing=10),
                               ft.Text(details, size=12, color=GREY)], spacing=0, expand=True),
                    manage_button, delete_button, sure], spacing=8),
            panel], spacing=8), padding=16)

    page.run_task(load)
    return screen(
        title("Courses", "Create and manage your courses."),
        message,
        card(ft.Column([ft.Text("New course", weight=ft.FontWeight.BOLD),
                        ft.Row([name, code], spacing=12),
                        ft.Row([level, year, ft.Container(expand=True), create_button], spacing=12)], spacing=12),
             padding=20),
        ft.Row(
            [
                search,
                ft.IconButton(
                    ft.Icons.SEARCH,
                    tooltip="Search",
                    on_click=lambda e: page.run_task(load),
                ),
                active_filter,
                ft.IconButton(
                    ft.Icons.REFRESH,
                    tooltip="Refresh courses",
                    on_click=lambda e: page.run_task(load),
                ),
            ],
            spacing=8,
        ),
        status,
        rows)