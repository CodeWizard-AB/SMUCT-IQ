# results_screen.py: marks, score and feedback for one attempt, and the exam history list.

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, screen, table, title
from frontend.pages.student.sample_data import HISTORY, mark

ICONS = {"right": (ft.Icons.CHECK_CIRCLE, ft.Colors.GREEN), "wrong": (ft.Icons.CANCEL, ft.Colors.RED),
         "pending": (ft.Icons.HOURGLASS_TOP, ft.Colors.ORANGE)}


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
