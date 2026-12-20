# overview_screen.py: the student's home, loaded from GET /api/v1/student/dashboard.

import flet as ft

from frontend.components.ui import GREY, banner
from frontend.components.widgets import screen, stats, table, title
from frontend.pages.student.exams_screen import exam_card
from frontend.services import exam_service, student_service
from frontend.services.api import ApiError


def overview_screen(page, on_open_exam):
    message, say = banner(page)
    heading = ft.Column([title("My dashboard", "Your exams at a glance.")])
    body = ft.Column([ft.ProgressRing()], spacing=16)

    async def load():
        try:
            data = await student_service.get_dashboard()
        except ApiError as error:
            body.controls = []
            say("error", str(error))
            return
        if data["welcome"]:
            heading.controls = [title("My dashboard", data["welcome"])]
        rows = [[r["title"], exam_service.local_time(r["published_at"]), f"{r['obtained']} / {r['total']}"]
                for r in data["results"]]
        body.controls = [
            stats(("Available exams", str(data["available"]), ft.Icons.ASSIGNMENT),
                  ("Completed", str(data["completed"]), ft.Icons.CHECK_CIRCLE),
                  ("Average score", f"{float(data['average']):.1f}%", ft.Icons.TRENDING_UP)),
            ft.Text("Available now", size=18, weight=ft.FontWeight.BOLD),
            *([exam_card(exam, on_open_exam) for exam in data["exams"][:2]]
              or [ft.Text("No exams are open right now.", color=GREY)]),
            ft.Text("Recent results", size=18, weight=ft.FontWeight.BOLD),
            table(["Exam", "Date", "Score"], rows) if rows else ft.Text("No published results yet.", color=GREY)]
        page.update()

    page.run_task(load)
    return screen(heading, message, body)