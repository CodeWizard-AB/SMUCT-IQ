# exams_screen.py: browse the exams from the server (GET /api/v1/student/exams), and read the instructions first.

import json

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, screen, title
from frontend.services import exam_service, student_service
from frontend.services.api import ApiError

AVAILABILITY_COLORS = {"upcoming": ft.Colors.BLUE, "available": ft.Colors.GREEN, "open": ft.Colors.GREEN,
                       "active": ft.Colors.GREEN, "closed": ft.Colors.ORANGE, "ended": ft.Colors.ORANGE,
                       "completed": ft.Colors.GREY}


def exam_card(exam, on_open):  # one exam in the list
    info = [exam["course"], exam["teacher"], f"{exam['minutes']} min", f"{exam['marks']} marks"]
    if exam["attempts_left"] is not None:
        info.append(f"{exam['attempts_left']} attempt" + ("" if exam["attempts_left"] == 1 else "s") + " left")
    when = []
    if exam["starts_at"]:
        when.append(f"Opens {exam_service.local_time(exam['starts_at'])}")
    if exam["ends_at"]:
        when.append(f"Closes {exam_service.local_time(exam['ends_at'])}")
    chips = []
    if exam["availability"]:
        chips.append(chip(exam["availability"].capitalize(), AVAILABILITY_COLORS.get(exam["availability"], ft.Colors.TEAL)))
    if exam["in_progress_id"]:
        chips.append(chip("In progress", ft.Colors.BLUE))
    return card(ft.Row([
        ft.Icon(ft.Icons.ASSIGNMENT, color=ft.Colors.TEAL),
        ft.Column([ft.Row([ft.Text(exam["title"], weight=ft.FontWeight.BOLD), *chips], spacing=8, wrap=True),
                   ft.Text(" · ".join(part for part in info if part), size=12, color=GREY),
                   ft.Text("  ·  ".join(when), size=12, color=ft.Colors.ORANGE, visible=bool(when))],
                  spacing=2, expand=True),
        ft.FilledButton("View details", on_click=lambda e: on_open(exam))]), padding=16)


def exams_screen(page, on_open_exam):
    message, say = banner(page)
    status = ft.Text("Loading exams...", color=GREY)
    exam_list = ft.Column(spacing=12)

    async def load():
        try:
            exams = await student_service.list_exams()
        except ApiError as error:
            status.value = ""
            say("error", str(error))
            return
        exam_list.controls = [exam_card(exam, on_open_exam) for exam in exams]
        status.value = "" if exams else "No exams yet. Published exams from your teachers will appear here."
        page.update()

    page.run_task(load)
    return screen(title("Available exams", "Published exams you can take."), message, status, exam_list)


def info_tile(label, value, icon):
    return card(ft.Row([ft.Icon(icon, color=ft.Colors.TEAL),
                        ft.Column([ft.Text(value, size=20, weight=ft.FontWeight.BOLD),
                                   ft.Text(label, color=GREY, size=12)], spacing=0)], spacing=12),
                padding=16, expand=True)


def instructions_screen(page, exam, on_start, on_back):
    message, say = banner(page)
    start_button = ft.FilledButton("Start exam", icon=ft.Icons.PLAY_ARROW, disabled=True)
    # TEMPORARY: shows what the server sends back when an attempt starts, until the quiz uses it
    debug_box = ft.TextField(label="Server response: copy all of this and send it to Claude", multiline=True,
                             read_only=True, min_lines=8, max_lines=20, visible=False)

    async def start(e):
        if "questions" in exam:  # (fake exams from sample_data already carry their questions)
            on_start(exam)
            return
        start_button.disabled = True
        message.visible = False
        page.update()
        problem, body = None, None
        try:
            body = await student_service.start_attempt(exam["id"])
        except ApiError as error:
            problem = str(error)
        start_button.disabled = False
        if problem:
            say("error", problem)
            return
        debug_box.value = json.dumps(body, indent=2, ensure_ascii=False)
        debug_box.visible = True
        say("success", "The attempt started. Copy the response below and send it to Claude.")

    start_button.on_click = start

    def agreed(e):  # the Start button works only after the box is ticked
        start_button.disabled = not e.control.value
        page.update()

    rules = ["The timer starts the moment you press Start exam and cannot be paused.",
             "Your answers are saved automatically while you work.",
             "You can move between questions at any time.",
             "When the time ends, your answers are submitted automatically.",
             "Do not close the app during the exam."]
    tiles = [info_tile("Duration", f"{exam['minutes']} min", ft.Icons.TIMER),
             info_tile("Total marks", str(exam["marks"]), ft.Icons.GRADE)]
    if exam["attempts_left"] is not None:
        tiles.append(info_tile("Attempts left", str(exam["attempts_left"]), ft.Icons.REPLAY))
    subtitle = " · ".join(part for part in (exam["course"], exam["teacher"]) if part)
    return screen(
        title(exam["title"], subtitle), message,
        ft.Row(tiles, spacing=12),
        card(ft.Column([ft.Text("Instructions from your teacher", weight=ft.FontWeight.BOLD),
                        ft.Text(exam["instructions"] or "Your teacher added no special instructions."),
                        ft.Divider(),
                        ft.Text("Exam rules", weight=ft.FontWeight.BOLD),
                        *[ft.Row([ft.Icon(ft.Icons.CHECK, size=18, color=ft.Colors.TEAL),
                                  ft.Text(rule, expand=True)], spacing=8) for rule in rules],
                        ft.Divider(),
                        ft.Checkbox(label="I have read the instructions", on_change=agreed),
                        ft.Row([ft.OutlinedButton("Back", on_click=lambda e: on_back()), start_button],
                               alignment=ft.MainAxisAlignment.END),
                        debug_box], spacing=10), padding=24))