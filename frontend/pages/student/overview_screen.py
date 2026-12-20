# overview_screen.py: the student's home: available and completed exams at a glance.

import flet as ft

from frontend.components.ui import GREY, card
from frontend.components.widgets import screen, stats, table, title
from frontend.pages.student.exams_screen import exam_card
from frontend.pages.student.sample_data import AVAILABLE_EXAMS, HISTORY, mark


def overview_screen(on_open_exam):
    rows = []
    percents = []
    for exam, date, answers in HISTORY:
        score, pending, _ = mark(exam, answers)
        rows.append([exam["title"], date, f"{score} / {exam['marks']}"])
        percents.append(score * 100 / exam["marks"])
    average = round(sum(percents) / len(percents))
    return screen(
        title("My dashboard", "Your exams at a glance."),
        stats(("Available exams", str(len(AVAILABLE_EXAMS)), ft.Icons.ASSIGNMENT),
              ("Completed", str(len(HISTORY)), ft.Icons.CHECK_CIRCLE),
              ("Average score", f"{average}%", ft.Icons.TRENDING_UP)),
        ft.Text("Available now", size=18, weight=ft.FontWeight.BOLD),
        *[exam_card(exam, on_open_exam) for exam in AVAILABLE_EXAMS[:2]],
        ft.Text("Recent results", size=18, weight=ft.FontWeight.BOLD),
        table(["Exam", "Date", "Score"], rows))
