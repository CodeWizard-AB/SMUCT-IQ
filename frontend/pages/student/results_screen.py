# results_screen.py: marks, score and feedback for one attempt, and the exam history list.
#
# attempt_result_screen() is real: it loads GET /attempts/{id}/result.
# results_screen() and history_screen() still use sample data (the history is connected in a later step).

import json

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, screen, table, title
from frontend.pages.student.sample_data import HISTORY, mark
from frontend.services import attempt_service
from frontend.services.api import ApiError

ICONS = {"right": (ft.Icons.CHECK_CIRCLE, ft.Colors.GREEN), "wrong": (ft.Icons.CANCEL, ft.Colors.RED),
         "pending": (ft.Icons.HOURGLASS_TOP, ft.Colors.ORANGE)}


# ---------- the real result of one attempt ----------
def result_card(number, row):  # one question: the student's answer, the right one, and the marks
    state = "pending" if row["is_correct"] is None and row["awarded"] is None else (
        "right" if row["is_correct"] or (row["awarded"] and row["awarded"] >= row["marks"] > 0) else "wrong")
    icon, color = ICONS[state]
    label = "Waiting for teacher" if state == "pending" else f"{row['awarded'] or 0} / {row['marks']} marks"
    rows = [ft.Row([ft.Icon(icon, color=color), ft.Text(f"{number}. {row['text']}", weight=ft.FontWeight.BOLD, expand=True),
                    chip(label, color)]),
            ft.Text(f"Your answer: {row['given'] or 'No answer'}")]
    if row["correct"] and state != "pending":  # the server only sends it when the release rules allow
        rows.append(ft.Text(f"Correct answer: {row['correct']}", color=ft.Colors.GREEN))
    if row["explanation"]:
        rows.append(ft.Text(f"Explanation: {row['explanation']}", size=12, color=GREY))
    return card(ft.Column(rows, spacing=6), padding=16)


def attempt_result_screen(page, attempt_id, exam_title, on_back, notice=None, back_label="Back to exams"):
    message, say = banner(page)
    spinner = ft.ProgressRing(width=18, height=18)
    body = ft.Column(spacing=16)
    if notice:
        say("error", notice)

    async def load():
        problem, result = None, None
        try:
            result = await attempt_service.get_result(attempt_id)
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
        summary.append(ft.Text(f"{result['pending']} answers are waiting for your teacher to mark." if result["pending"]
                               else "Everything has been marked.", color=GREY))
        body.controls = [card(ft.Column(summary, spacing=10), padding=24)]
        if result["rows"]:
            body.controls += [ft.Text("Question by question", size=18, weight=ft.FontWeight.BOLD),
                              *[result_card(n, row) for n, row in enumerate(result["rows"], 1)]]
        if obtained is None and total is None:  # we did not recognise the field names: show what the server sent
            body.controls.append(ft.TextField(label="What the server sent (send this to the developer)",
                                              value=json.dumps(result["raw"], indent=2), multiline=True,
                                              read_only=True, min_lines=6, max_lines=14))
        page.update()

    page.run_task(load)
    return screen(title("Results", exam_title), message, spinner, body,
                  ft.Row([ft.OutlinedButton(back_label, icon=ft.Icons.ARROW_BACK, on_click=lambda e: on_back())]))


# ---------- still sample data: the history list and its result view ----------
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


def history_screen(on_view):
    table_rows = []
    for exam, date, answers in HISTORY:
        score, pending, _ = mark(exam, answers)
        table_rows.append([exam["title"], exam["course"], date, f"{score} / {exam['marks']}",
                           ft.TextButton("View", on_click=lambda e, exam=exam, answers=answers: on_view(exam, answers))])
    return screen(title("Exam history", "Your previous attempts."),
                  table(["Exam", "Course", "Date", "Score", ""], table_rows))