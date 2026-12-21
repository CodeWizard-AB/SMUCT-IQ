# overview_screen.py: the teacher's home screen, loaded from GET /api/v1/teacher/dashboard.

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import STATUS_COLORS, chip, screen, stats, title
from frontend.services import dashboard_service
from frontend.services.api import ApiError


def upcoming_row(exam):
    details = " · ".join(part for part in (exam["course"], f"{exam['minutes']} min",
                                           f"{exam['questions']} questions", f"{exam['marks']} marks") if part)
    return ft.Row([ft.Column([ft.Text(exam["title"], weight=ft.FontWeight.BOLD),
                              ft.Text(details, size=12, color=GREY),
                              ft.Text(f"Opens {exam['opens']}" if exam["opens"] else "No opening time set",
                                      size=12, color=GREY)], spacing=2, expand=True),
                   chip(exam["status"], STATUS_COLORS.get(exam["status"], ft.Colors.TEAL))])


def activity_row(item):
    return ft.Row([ft.Icon(ft.Icons.HISTORY, size=18, color=GREY),
                   ft.Column([ft.Text(item["summary"], size=13),
                              ft.Text(f"{item['who']} · {item['time']}", size=11, color=GREY)],
                             spacing=0, expand=True)], spacing=10)


def section(heading, rows, empty, refresh):
    body = rows or [ft.Text(empty, color=GREY)]
    return card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(heading, weight=ft.FontWeight.BOLD, size=16, expand=True),
                        ft.IconButton(
                            ft.Icons.REFRESH,
                            tooltip=f"Refresh {heading.lower()}",
                            on_click=lambda e: refresh(),
                        ),
                    ]
                ),
                *body,
            ],
            spacing=14,
        ),
        padding=20,
        expand=True,
    )


def overview_screen(page, on_quick_action=None):
    message, say = banner(page)
    body = ft.Column([ft.ProgressRing()], spacing=16)
    feeds = {"activity": [], "upcoming": []}
    activity_section = ft.Container()
    upcoming_section = ft.Container()

    def update_feeds():
        activity_section.content = section(
            "Recent activity",
            [activity_row(item) for item in feeds["activity"]],
            "No activity yet.",
            lambda: page.run_task(refresh_activity),
        )
        upcoming_section.content = section(
            "Upcoming exams",
            [upcoming_row(exam) for exam in feeds["upcoming"]],
            "No upcoming exams.",
            lambda: page.run_task(refresh_upcoming),
        )
        page.update()

    async def refresh_activity():
        try:
            feeds["activity"] = await dashboard_service.list_activity()
        except ApiError as error:
            say("error", str(error))
            return
        update_feeds()

    async def refresh_upcoming():
        try:
            feeds["upcoming"] = await dashboard_service.list_upcoming()
        except ApiError as error:
            say("error", str(error))
            return
        update_feeds()

    async def load():
        try:
            data = await dashboard_service.get_dashboard()
        except ApiError as error:
            body.controls = []
            say("error", str(error))
            return
        feeds["activity"] = data["activity"]
        feeds["upcoming"] = data["upcoming"]
        update_feeds()

        actions = []
        if on_quick_action:
            action_handlers = {
                "generate_questions": on_quick_action.get("generate_questions"),
                "create_exam": on_quick_action.get("create_exam"),
            }
            actions = [
                ft.FilledButton(
                    action["label"],
                    icon=(
                        ft.Icons.AUTO_AWESOME
                        if action["key"] == "generate_questions"
                        else ft.Icons.ADD_CIRCLE
                    ),
                    on_click=lambda e, handler=action_handlers.get(action["key"]): (
                        handler() if handler else None
                    ),
                )
                for action in data["quick_actions"]
                if action["key"] in action_handlers
            ]
        body.controls = [
            stats(("Questions", str(data["questions"]), ft.Icons.LIBRARY_BOOKS),
                  ("Exams", str(data["exams"]), ft.Icons.ASSIGNMENT),
                  ("Published", str(data["published"]), ft.Icons.CHECK_CIRCLE),
                  ("Drafts", str(data["drafts"]), ft.Icons.EDIT_NOTE)),
            stats(("Student attempts", str(data["attempts"]), ft.Icons.GROUPS),
                  (
                      "Average score",
                      "—" if data["average"] is None else f"{data['average']:.1f}%",
                      ft.Icons.TRENDING_UP,
                  )),
        ]
        if actions:
            body.controls.append(ft.Row(actions, spacing=10, wrap=True))
        body.controls.append(
            ft.Row(
                [upcoming_section, activity_section],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
        )
        page.update()

    page.run_task(load)
    return screen(title("Overview", "How your questions, exams and students are doing."), message, body)