# exams_screen.py: browse the published exams, and read the instructions before starting.

import flet as ft

from frontend.components.ui import GREY, card
from frontend.components.widgets import chip, screen, title
from frontend.pages.student.sample_data import AVAILABLE_EXAMS


def exam_card(exam, on_open):  # one exam in the list
    return card(ft.Row([
        ft.Icon(ft.Icons.ASSIGNMENT, color=ft.Colors.TEAL),
        ft.Column([ft.Text(exam["title"], weight=ft.FontWeight.BOLD),
                   ft.Text(f"{exam['course']} · {exam['teacher']} · {exam['minutes']} min · "
                           f"{exam['marks']} marks · {len(exam['questions'])} questions", size=12, color=GREY),
                   ft.Text(exam["closes"], size=12, color=ft.Colors.ORANGE)], spacing=2, expand=True),
        ft.FilledButton("View details", on_click=lambda e: on_open(exam))]), padding=16)


def exams_screen(on_open_exam):
    return screen(title("Available exams", "Published exams you can take."),
                  *[exam_card(exam, on_open_exam) for exam in AVAILABLE_EXAMS])


def info_tile(label, value, icon):
    return card(ft.Row([ft.Icon(icon, color=ft.Colors.TEAL),
                        ft.Column([ft.Text(value, size=20, weight=ft.FontWeight.BOLD),
                                   ft.Text(label, color=GREY, size=12)], spacing=0)], spacing=12),
                padding=16, expand=True)


def instructions_screen(page, exam, on_start, on_back):
    start_button = ft.FilledButton("Start exam", icon=ft.Icons.PLAY_ARROW, disabled=True,
                                   on_click=lambda e: on_start(exam))

    def agreed(e):  # the Start button works only after the box is ticked
        start_button.disabled = not e.control.value
        page.update()

    rules = ["The timer starts the moment you press Start exam and cannot be paused.",
             "Your answers are saved automatically while you work.",
             "You can move between questions at any time.",
             "When the time ends, your answers are submitted automatically.",
             "Do not close the app during the exam."]
    return screen(
        title(exam["title"], f"{exam['course']} · {exam['teacher']}"),
        ft.Row([info_tile("Duration", f"{exam['minutes']} min", ft.Icons.TIMER),
                info_tile("Total marks", str(exam["marks"]), ft.Icons.GRADE),
                info_tile("Questions", str(len(exam["questions"])), ft.Icons.QUIZ)], spacing=12),
        card(ft.Column([ft.Text("Instructions from your teacher", weight=ft.FontWeight.BOLD),
                        ft.Text(exam["instructions"]),
                        ft.Divider(),
                        ft.Text("Exam rules", weight=ft.FontWeight.BOLD),
                        *[ft.Row([ft.Icon(ft.Icons.CHECK, size=18, color=ft.Colors.TEAL),
                                  ft.Text(rule, expand=True)], spacing=8) for rule in rules],
                        ft.Divider(),
                        ft.Checkbox(label="I have read the instructions", on_change=agreed),
                        ft.Row([ft.OutlinedButton("Back", on_click=lambda e: on_back()), start_button],
                               alignment=ft.MainAxisAlignment.END)], spacing=10), padding=24))
