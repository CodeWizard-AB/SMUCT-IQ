# results_screen.py: marks, score and feedback for one attempt, and the exam history list.
#
# attempt_result_screen() loads a result by attempt or result ID.
# history_screen() loads the paginated GET /student/results endpoint.
# results_screen() (sample data) is no longer used by the dashboard.

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, screen, table, title
from frontend.pages.student.sample_data import mark
from frontend.services import attempt_service, result_service
from frontend.services.api import ApiError

ICONS = {"right": (ft.Icons.CHECK_CIRCLE, ft.Colors.GREEN), "wrong": (ft.Icons.CANCEL, ft.Colors.RED),
         "pending": (ft.Icons.HOURGLASS_TOP, ft.Colors.ORANGE)}


# ---------- the real result of one attempt ----------
def result_card(number, row):
    state = "pending" if row["is_correct"] is None and row["awarded"] is None else (
        "right" if row["is_correct"] or (row["awarded"] and row["awarded"] >= row["marks"] > 0) else "wrong")
    icon, color = ICONS[state]
    label = "Awaiting grading" if state == "pending" else f"{row['awarded'] or 0} / {row['marks']} marks"
    rows = [ft.Row([ft.Icon(icon, color=color), ft.Text(f"{number}. {row['text']}", weight=ft.FontWeight.BOLD, expand=True),
                    chip(label, color)]),
            ft.Text(f"Your answer: {row['given'] or 'No answer'}")]
    if row["correct"] and state != "pending":  # the server only sends it when the release rules allow
        rows.append(ft.Text(f"Correct answer: {row['correct']}", color=ft.Colors.GREEN))
    if row["explanation"]:
        rows.append(ft.Text(f"Explanation: {row['explanation']}", size=12, color=GREY))
    return card(ft.Column(rows, spacing=6), padding=16)


def attempt_result_screen(
    page,
    attempt_id,
    exam_title,
    on_back,
    notice=None,
    back_label="Back to exams",
    result_id=None,
):
    message, say = banner(page)
    spinner = ft.ProgressRing(width=18, height=18)
    body = ft.Column(spacing=16)
    if notice:
        say("error", notice)

    async def load():
        problem, result = None, None
        try:
            result = (
                await attempt_service.get_result_by_id(result_id)
                if result_id
                else await attempt_service.get_result(attempt_id)
            )
        except ApiError as error:
            problem = str(error)
        spinner.visible = False
        if problem:  # for example the result is not published yet
            body.controls = [card(ft.Text("Your exam was handed in. Your result is not available yet.", color=GREY),
                                  padding=24)]
            say("error", problem)
            return
        obtained, total, percent = result["obtained"], result["total"], result["percent"]
        if percent is None and isinstance(obtained, (int, float)) and total:
            percent = round(obtained * 100 / total)
        headline = [ft.Text(f"{obtained} / {total}" if obtained is not None and total is not None else "Submitted",
                            size=40, weight=ft.FontWeight.BOLD)]
        if percent is not None:
            headline.append(ft.Text(f"{percent}%", size=20, color=GREY))
        if result["passed"] is not None:
            headline.append(chip("Passed" if result["passed"] else "Not passed",
                                 ft.Colors.GREEN if result["passed"] else ft.Colors.RED))
        summary = [ft.Row(headline, spacing=12, vertical_alignment=ft.CrossAxisAlignment.END)]
        if isinstance(obtained, (int, float)) and total:
            summary.append(ft.ProgressBar(value=min(1, obtained / total), bar_height=10, border_radius=5))
        if result["grading_status"] != "complete":
            summary.append(ft.Text("Your teacher is still grading this result.", color=GREY))
        elif result["publication_status"] != "published":
            summary.append(ft.Text("Your result is waiting for release by your teacher.", color=GREY))
        elif not result["answer_review_available"]:
            summary.append(ft.Text("Answer-by-answer review is not available.", color=GREY))
        else:
            summary.append(ft.Text("Your result and answer review are ready.", color=GREY))
        body.controls = [card(ft.Column(summary, spacing=10), padding=24)]
        if result["rows"]:
            body.controls += [ft.Text("Question by question", size=18, weight=ft.FontWeight.BOLD),
                              *[result_card(n, row) for n, row in enumerate(result["rows"], 1)]]
        page.update()

    page.run_task(load)
    return screen(title("Results", exam_title), message, spinner, body,
                  ft.Row([ft.OutlinedButton(back_label, icon=ft.Icons.ARROW_BACK, on_click=lambda e: on_back())]))


# ---------- the real exam history ----------
def history_status(row):  # a small label that says where this result stands
    if row.get("publication_status") not in (None, "published"):
        return chip("Not published yet", ft.Colors.ORANGE)
    if row.get("grading_status") in ("pending", "partially_graded", "in_progress"):
        return chip("Being marked", ft.Colors.ORANGE)
    if row.get("passed") is True:
        return chip("Passed", ft.Colors.GREEN)
    if row.get("passed") is False:
        return chip("Not passed", ft.Colors.RED)
    return chip(str(row.get("grading_status") or "Submitted").replace("_", " ").capitalize(), ft.Colors.GREY)


def history_screen(page, on_view):
    """on_view(result_id, attempt_id, exam_title) opens one result."""
    from frontend.pages.student.performance_screen import (  # small helpers shared with Performance
        percent_text,
        when,
    )
    message, say = banner(page)
    status = ft.Text("Loading your history...", color=GREY)
    body = ft.Column(spacing=12)

    async def load():
        try:
            rows = await result_service.list_results()
        except ApiError as error:
            status.value = ""
            say("error", str(error))
            return
        if not rows:
            status.value = "No finished exams yet. Your results will appear here after you submit an exam."
            page.update()
            return
        status.value = f"{len(rows)} result{'s' if len(rows) != 1 else ''}"
        body.controls = [table(["Exam", "Date", "Score", "Percent", "Status", ""], [
            [r.get("exam_title", ""), when(r.get("submitted_at")),
             f"{r.get('obtained_marks')} / {r.get('total_marks')}" if r.get("obtained_marks") is not None else "—",
             percent_text(r.get("percentage")), history_status(r),
             ft.TextButton(
                 "View",
                 on_click=lambda e, r=r: on_view(
                     r.get("result_id"),
                     r.get("attempt_id"),
                     r.get("exam_title", "Exam"),
                 ),
             )]
            for r in rows])]
        page.update()

    page.run_task(load)
    return screen(title("Exam history", "Your previous attempts."), message, status, body)


# ---------- old sample-data version (not used by the dashboard any more) ----------
def feedback_card(number, q, given, result):  # one question with the student's answer and the right one
    icon, color = ICONS[result]
    got = q["marks"] if result == "right" else 0
    rows = [ft.Row([ft.Icon(icon, color=color), ft.Text(f"{number}. {q['text']}", weight=ft.FontWeight.BOLD, expand=True),
                    chip("Waiting for teacher" if result == "pending" else f"{got} / {q['marks']} marks", color)]),
            ft.Text(f"Your answer: {given or 'No answer'}")]
    if result != "pending":
        rows.append(ft.Text(f"Correct answer: {q['correct']}", color=ft.Colors.GREEN))
    rows.append(ft.Text(f"Explanation: {q['explanation']}", size=12, color=GREY))
    return card(ft.Column(rows, spacing=6), padding=16)


def results_screen(page, exam, answers, on_back, notice=None, back_label="Back to exams"):
    score, pending, rows = mark(exam, answers)
    total = exam["marks"]
    percent = round(score * 100 / total)
    message, say = banner(page)
    if notice:
        say("error", notice)
    return screen(
        title("Results", exam["title"]), message,
        card(ft.Column([
            ft.Row([ft.Text(f"{score} / {total}", size=40, weight=ft.FontWeight.BOLD),
                    ft.Text(f"{percent}%", size=20, color=GREY)], spacing=12,
                   vertical_alignment=ft.CrossAxisAlignment.END),
            ft.ProgressBar(value=score / total, bar_height=10, border_radius=5),
            ft.Text(f"{pending} marks are waiting for your teacher to mark the short answers." if pending
                    else "Everything has been marked.", color=GREY),
            ft.Text("Teacher feedback: Good understanding of keys. Review the normal forms once more.",
                    italic=True)], spacing=10), padding=24),
        ft.Text("Question by question", size=18, weight=ft.FontWeight.BOLD),
        *[feedback_card(i + 1, q, given, result) for i, (q, given, result) in enumerate(rows)],
        ft.Row([ft.OutlinedButton(back_label, icon=ft.Icons.ARROW_BACK, on_click=lambda e: on_back())]))
