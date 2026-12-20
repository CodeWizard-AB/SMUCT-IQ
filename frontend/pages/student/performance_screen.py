# performance_screen.py: how the student is doing overall (GET /api/v1/student/performance and /performance/topics).

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import screen, table, title
from frontend.services import exam_service, result_service
from frontend.services.api import ApiError


def number(value):
    """The server sends scores as text like "85.50". Turn it into a number, or None."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def percent_text(value):
    n = number(value)
    return "—" if n is None else f"{n:.0f}%"


def when(iso):  # "2026-12-20T18:59:03Z" -> the student's local time
    if not iso:
        return ""
    try:
        return exam_service.local_time(iso)
    except Exception:  # if that helper is missing or does not like the text, show it plainly
        return str(iso)[:16].replace("T", " ")


def bar(value):  # a progress bar with the percentage next to it
    n = number(value)
    return ft.Row([ft.ProgressBar(value=0 if n is None else max(0, min(1, n / 100)), width=120, bar_height=8,
                                  border_radius=4), ft.Text(percent_text(value))], spacing=8)


def tile(label, value, icon):
    return card(ft.Row([ft.Icon(icon, color=ft.Colors.TEAL, size=28),
                        ft.Column([ft.Text(value, size=22, weight=ft.FontWeight.BOLD),
                                   ft.Text(label, color=GREY, size=12)], spacing=0)], spacing=12),
                padding=16, expand=True)


def performance_screen(page):
    message, say = banner(page)
    status = ft.Text("Loading your performance...", color=GREY)
    body = ft.Column(spacing=16)

    async def load():
        try:
            data = await result_service.performance()
        except ApiError as error:
            status.value = ""
            say("error", str(error))
            return
        try:
            topics = await result_service.performance_topics()
        except ApiError:  # the rest of the page still works without topics
            topics = []
        status.value = ""
        recent, subjects = data.get("recent_performance") or [], data.get("subject_performance") or []
        body.controls = [
            ft.Row([tile("Exams attempted", str(data.get("total_exams_attempted") or 0), ft.Icons.EDIT_NOTE),
                    tile("Exams completed", str(data.get("total_exams_completed") or 0), ft.Icons.TASK_ALT),
                    tile("Average score", percent_text(data.get("average_score")), ft.Icons.INSIGHTS),
                    tile("Highest", percent_text(data.get("highest_score")), ft.Icons.ARROW_UPWARD),
                    tile("Lowest", percent_text(data.get("lowest_score")), ft.Icons.ARROW_DOWNWARD)], spacing=12)]
        if not recent and not subjects:
            body.controls.append(card(ft.Text("Nothing to show yet. Take an exam and your results will appear here.",
                                              color=GREY), padding=24))
        if recent:
            body.controls += [ft.Text("Recent exams", size=18, weight=ft.FontWeight.BOLD),
                              table(["Exam", "Course", "Date", "Score"],
                                    [[r.get("exam_title", ""), r.get("subject", ""), when(r.get("submitted_at")),
                                      bar(r.get("percentage"))] for r in recent])]
        if subjects:
            body.controls += [ft.Text("By course", size=18, weight=ft.FontWeight.BOLD),
                              table(["Course", "Exams done", "Average", "Highest", "Lowest"],
                                    [[f"{s.get('subject', '')} ({s.get('course_code', '')})", str(s.get("exams_completed") or 0),
                                      bar(s.get("average_score")), percent_text(s.get("highest_score")),
                                      percent_text(s.get("lowest_score"))] for s in subjects])]
        if topics:
            body.controls += [ft.Text("By topic", size=18, weight=ft.FontWeight.BOLD),
                              table(["Topic", "Course", "Questions", "Marks", "Average"],
                                    [[t.get("topic", ""), t.get("subject", ""), str(t.get("questions_count") or 0),
                                      f"{t.get('obtained_marks') or 0} / {t.get('total_marks') or 0}",
                                      bar(t.get("average_score"))] for t in topics])]
        page.update()

    page.run_task(load)
    return screen(title("Performance", "How you are doing across your exams."), message, status, body)
