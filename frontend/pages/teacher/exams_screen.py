# exams_screen.py: create exams, then publish, schedule, close or archive them (look only).

import flet as ft

from frontend.components.question_card import question_card
from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import STATUS_COLORS, chip, screen, title
from frontend.services import question_service
from frontend.services.api import ApiError

# status -> the button that moves the exam to its next step
NEXT_STEP = {"Draft": "Publish", "Scheduled": "Publish now", "Published": "Close", "Closed": "Archive", "Archived": None}
EXAMS = [("Normalization Quiz", "Database Systems", "Published", "30 min · 20 marks · 58 attempts"),
         ("SQL Joins Test", "Database Systems", "Scheduled", "45 min · 30 marks · opens 25 Dec, 10:00"),
         ("Python Basics", "Programming 1", "Closed", "20 min · 10 marks · 70 attempts"),
         ("Midterm Draft", "Data Structures", "Draft", "60 min · 50 marks · not published"),
         ("Last Year Final", "Programming 1", "Archived", "90 min · 100 marks · 66 attempts")]


def exam_row(name, course, status, info):
    next_step = NEXT_STEP[status]
    buttons = [ft.OutlinedButton("View attempts", icon=ft.Icons.BAR_CHART)]
    if next_step:
        buttons.append(ft.FilledButton(next_step))
    return card(ft.Row([ft.Column([ft.Row([ft.Text(name, weight=ft.FontWeight.BOLD),
                                           chip(status, STATUS_COLORS[status])], spacing=10),
                                   ft.Text(f"{course} · {info}", size=12, color=GREY)], spacing=2, expand=True),
                        *buttons], spacing=8), padding=16)


def exams_screen():
    return screen(title("Exams", "Publish, schedule, close or archive exams, and see how students did."),
                  *[exam_row(*exam) for exam in EXAMS])


def create_exam_screen(page):
    message, say = banner(page)  # red message box for errors
    status = ft.Text("Loading your questions...", color=GREY)
    picks = []  # one checkbox per question, filled in once the questions arrive
    pick_list = ft.Column(spacing=4)

    # ---------- load the teacher's questions from the server (GET /api/v1/questions) ----------
    async def load():
        problem = None
        try:
            loaded = await question_service.list_questions()
        except ApiError as error:
            problem = str(error)

        if problem:
            status.value = ""
            say("error", problem)
            return
        picks[:] = [ft.Checkbox(label=q["text"], data=q) for q in loaded]  # data keeps the whole question
        pick_list.controls = picks
        status.value = f"{len(picks)} questions in your bank" if picks else "Your question bank is empty."
        page.update()

    page.run_task(load)  # starts loading as soon as the screen is on the page
    return screen(
        title("Create an exam", "Set it up, pick questions from your bank, then save or publish."),
        message,
        card(ft.Column([
            ft.TextField(label="Exam title"),
            ft.Row([ft.Dropdown(label="Course", value="Database Systems", expand=True,
                                options=[ft.DropdownOption(key=c, text=c) for c in
                                         ("Database Systems", "Programming 1", "Data Structures")]),
                    ft.TextField(label="Duration (minutes)", value="30", width=170, keyboard_type=ft.KeyboardType.NUMBER),
                    ft.TextField(label="Total marks", value="20", width=150, keyboard_type=ft.KeyboardType.NUMBER)],
                   spacing=12),
            ft.TextField(label="Instructions for students", multiline=True, min_lines=3, max_lines=5,
                         hint_text="For example: answer all questions. No calculators."),
            ft.TextField(label="Opens on (optional)", hint_text="25 Dec 2026, 10:00", prefix_icon=ft.Icons.SCHEDULE),
            ft.Text("Questions", weight=ft.FontWeight.BOLD),
            status,
            pick_list,
            ft.Row([ft.OutlinedButton("Save as draft"), ft.FilledButton("Publish exam", icon=ft.Icons.PUBLISH)],
                   alignment=ft.MainAxisAlignment.END),
        ], spacing=14), padding=24))