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


def section(heading, rows, empty):
    body = rows or [ft.Text(empty, color=GREY)]
    return card(ft.Column([ft.Text(heading, weight=ft.FontWeight.BOLD, size=16), *body], spacing=14),
                padding=20, expand=True)


def overview_screen(page):
    message, say = banner(page)
    body = ft.Column([ft.ProgressRing()], spacing=16)

    async def load():
        try:
            data = await dashboard_service.get_dashboard()
        except ApiError as error:
            body.controls = []
            say("error", str(error))
            return
        body.controls = [
            stats(("Questions", str(data["questions"]), ft.Icons.LIBRARY_BOOKS),
                  ("Exams", str(data["exams"]), ft.Icons.ASSIGNMENT),
                  ("Published", str(data["published"]), ft.Icons.CHECK_CIRCLE),
                  ("Drafts", str(data["drafts"]), ft.Icons.EDIT_NOTE)),
            stats(("Student attempts", str(data["attempts"]), ft.Icons.GROUPS),
                  ("Average score", f"{data['average']:.1f}%", ft.Icons.TRENDING_UP)),
            ft.Row([section("Upcoming exams", [upcoming_row(e) for e in data["upcoming"]], "No upcoming exams."),
                    section("Recent activity", [activity_row(a) for a in data["activity"]], "No activity yet.")],
                   spacing=16, vertical_alignment=ft.CrossAxisAlignment.START)]
        page.update()

    page.run_task(load)
    return screen(title("Overview", "How your questions, exams and students are doing."), message, body)