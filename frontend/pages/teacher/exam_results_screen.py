# exam_results_screen.py: one exam's results for the teacher: numbers, who passed, attempts, and mark changes.

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, screen, stats, table, title
from frontend.services import exam_results_service as results_service
from frontend.services import exam_service
from frontend.services.api import ApiError

ATTEMPT_COLORS = {"in_progress": ft.Colors.BLUE, "submitted": ft.Colors.GREEN, "timed_out": ft.Colors.ORANGE}


def minutes(seconds):  # 750 -> "12m 30s"
    return f"{seconds // 60}m {seconds % 60}s" if seconds else ""


def percent(value):
    return f"{float(value):.1f}%"


def label(text):  # "in_progress" -> "In progress"
    return text.replace("_", " ").capitalize() if text else ""


def exam_results_screen(page, exam, back):
    """exam is an exam dict from exam_service. back() returns to the exams list."""
    message, say = banner(page)
    body = ft.Column([ft.ProgressRing()], spacing=16)
    adjust_area = ft.Column(spacing=0)
    data = {}

    # ---------- changing a student's marks ----------
    def open_adjust(result):
        marks = ft.TextField(label=f"New marks (out of {result['total']})", value=str(result["obtained"]), width=220,
                             keyboard_type=ft.KeyboardType.NUMBER)
        reason = ft.TextField(label="Reason for the change", expand=True)
        save_button = ft.FilledButton("Save marks", icon=ft.Icons.SAVE)

        async def save():
            try:
                value = float(marks.value)
            except ValueError:
                say("error", "Marks must be a number.")
                return
            if value < 0 or (result["total"] and value > float(result["total"])):
                say("error", f"Marks must be between 0 and {result['total']}.")
                return
            if not reason.value.strip():
                say("error", "Write a reason. It is saved with the change.")
                return
            save_button.disabled = True
            page.update()
            problem = None
            try:
                await results_service.adjust_result(result["id"], int(value) if value.is_integer() else value,
                                                    reason.value.strip())
            except ApiError as error:
                problem = str(error)
            save_button.disabled = False
            if problem:
                say("error", problem)
                return
            message.visible = False
            adjust_area.controls = []
            await load()

        def cancel():
            adjust_area.controls = []
            page.update()

        save_button.on_click = save
        adjust_area.controls = [card(ft.Column([
            ft.Text(f"Change marks for {result['student']} (attempt {result['number']})", weight=ft.FontWeight.BOLD),
            ft.Row([marks, reason], spacing=12),
            ft.Row([ft.OutlinedButton("Cancel", on_click=cancel), save_button],
                   alignment=ft.MainAxisAlignment.END, spacing=8)], spacing=12), padding=16)]
        page.update()

    # ---------- showing everything ----------
    def render():
        s, a = data["stats"], data["analytics"]
        result_rows = [[r["student"], str(r["number"]), exam_service.local_time(r["submitted"]),
                        f"{r['obtained']} / {r['total']}", percent(r["percentage"]),
                        chip("Passed", ft.Colors.GREEN) if r["passed"] else chip("Not passed", ft.Colors.RED),
                        label(r["grading"]), label(r["publication"]),
                        ft.OutlinedButton("Change marks", on_click=lambda e, r=r: open_adjust(r))]
                       for r in data["results"]]
        attempt_rows = [[x["student"], str(x["number"]), chip(label(x["status"]), ATTEMPT_COLORS.get(x["status"], ft.Colors.GREY)),
                         exam_service.local_time(x["started"]), exam_service.local_time(x["submitted"]),
                         minutes(x["seconds"]), label(x["grading"])] for x in data["attempts"]]
        question_rows = [[str(q["position"] or i), q["text"], str(q["graded"]), str(q["correct"]), percent(q["percent"])]
                         for i, q in enumerate(a["questions"], 1)]

        def section(heading, content, empty):
            return ft.Column([ft.Text(heading, size=18, weight=ft.FontWeight.BOLD),
                              content if content is not None else ft.Text(empty, color=GREY)], spacing=8)

        body.controls = [
            stats(("Enrolled", str(s["enrolled"]), ft.Icons.GROUPS), ("Attempted", str(s["attempted"]), ft.Icons.EDIT_NOTE),
                  ("Completed", str(s["completed"]), ft.Icons.CHECK_CIRCLE),
                  ("Participation", percent(s["participation"]), ft.Icons.PIE_CHART)),
            stats(("Class average", str(a["average"]), ft.Icons.TRENDING_UP), ("Highest", str(a["highest"]), ft.Icons.ARROW_UPWARD),
                  ("Lowest", str(a["lowest"]), ft.Icons.ARROW_DOWNWARD),
                  ("Waiting for grading", str(a["pending"]), ft.Icons.HOURGLASS_EMPTY)),
            section("Results", table(["Student", "Attempt", "Submitted", "Marks", "Percent", "Result", "Grading",
                                      "Published", ""], result_rows) if result_rows else None, "No results yet."),
            adjust_area,
            section("Attempts", table(["Student", "Attempt", "Status", "Started", "Submitted", "Time spent", "Grading"],
                                      attempt_rows) if attempt_rows else None, "Nobody has started this exam yet."),
            section("Question performance", table(["#", "Question", "Graded", "Correct", "Score"], question_rows)
                    if question_rows else None, "No question numbers yet."),
        ]
        page.update()

    async def load():
        problem = None
        try:
            data["stats"] = await results_service.get_statistics(exam["id"])
            data["analytics"] = await results_service.get_analytics(exam["id"])
            data["results"] = await results_service.list_results(exam["id"])
            data["attempts"] = await results_service.list_attempts(exam["id"])
        except ApiError as error:
            problem = str(error)
        if problem:
            body.controls = []
            say("error", problem)
            return
        render()

    page.run_task(load)
    return screen(
        ft.Row([ft.TextButton("Back to exams", icon=ft.Icons.ARROW_BACK, on_click=lambda e: back())]),
        title(exam["title"], "How your students did in this exam."),
        message, body)