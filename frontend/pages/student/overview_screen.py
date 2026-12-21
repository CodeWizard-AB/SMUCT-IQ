"""Student dashboard backed by the dashboard, activity, and upcoming-exam APIs."""

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import screen, stats, table, title
from frontend.pages.student.exams_screen import exam_card
from frontend.services import exam_service, student_service
from frontend.services.api import ApiError


def overview_screen(page, on_open_exam):
    message, say = banner(page)
    heading = ft.Column([title("My dashboard", "Your exams and progress at a glance.")])
    body = ft.Column([ft.ProgressRing()], spacing=16)

    async def load():
        try:
            data = await student_service.get_dashboard()
        except ApiError as error:
            body.controls = []
            say("error", str(error))
            return

        activity_error = None
        upcoming_error = None
        try:
            activity = await student_service.list_activity()
        except ApiError as error:
            activity, activity_error = [], str(error)
        try:
            upcoming = await student_service.list_dashboard_upcoming()
        except ApiError as error:
            upcoming, upcoming_error = [], str(error)

        if data["welcome"]:
            heading.controls = [title("My dashboard", data["welcome"])]
        average = data["average"]
        rows = [
            [
                result["title"],
                exam_service.local_time(result["published_at"]),
                f"{result['obtained']} / {result['total']}",
                f"{float(result['percentage']):.1f}%",
            ]
            for result in data["results"]
        ]
        body.controls = [
            stats(
                ("Available", str(data["available"]), ft.Icons.ASSIGNMENT),
                ("Upcoming", str(data["upcoming"]), ft.Icons.EVENT),
                ("Completed", str(data["completed"]), ft.Icons.CHECK_CIRCLE),
                (
                    "Average score",
                    "—" if average is None else f"{average:.1f}%",
                    ft.Icons.TRENDING_UP,
                ),
            ),
            ft.Text("Ready to take", size=18, weight=ft.FontWeight.BOLD),
            *(
                [exam_card(exam, on_open_exam) for exam in data["exams"][:3]]
                or [ft.Text("No exams are currently available.", color=GREY)]
            ),
            ft.Text("Coming up", size=18, weight=ft.FontWeight.BOLD),
        ]
        if upcoming_error:
            body.controls.append(
                ft.Text(f"Upcoming exams could not load: {upcoming_error}", color=GREY)
            )
        elif upcoming:
            body.controls.extend(exam_card(exam, on_open_exam) for exam in upcoming[:3])
        else:
            body.controls.append(ft.Text("No upcoming exams scheduled.", color=GREY))
        body.controls.extend(
            [
                ft.Text("Recent results", size=18, weight=ft.FontWeight.BOLD),
                table(["Exam", "Published", "Score", "Percent"], rows)
                if rows
                else ft.Text("No published results yet.", color=GREY),
                ft.Text("Recent activity", size=18, weight=ft.FontWeight.BOLD),
            ]
        )
        if activity_error:
            body.controls.append(ft.Text(f"Activity could not load: {activity_error}", color=GREY))
        elif activity:
            body.controls.append(
                card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.HISTORY, size=18, color=GREY),
                                    ft.Text(item["summary"], expand=True),
                                    ft.Text(
                                        exam_service.local_time(item["occurred_at"]),
                                        size=12,
                                        color=GREY,
                                    ),
                                ],
                                spacing=12,
                            )
                            for item in activity[:8]
                        ],
                        spacing=12,
                    ),
                    padding=18,
                )
            )
        else:
            body.controls.append(ft.Text("Your recent activity will appear here.", color=GREY))
        page.update()

    page.run_task(load)
    return screen(heading, message, body)
