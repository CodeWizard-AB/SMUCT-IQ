# quiz_screen.py: the exam itself: question, timer, auto-save, question navigator, submit.
#
#   [ exam title ]        [ saved ]            [ 29:41 ]
#   +--------------------------------+  +-----------+
#   |  Question 2 of 5               |  | 1 2 3 4 5 |  <- question navigator
#   |  ( ) option   ( ) option ...   |  +-----------+
#   +--------------------------------+
#   [Previous] [Next]                              [Submit exam]
#
# starting_screen() asks the server to start the attempt and then opens the quiz.
# Answers are saved to the server: a chosen option at once, a typed answer when the student leaves the box
# or moves to another question. Submit (or the timer) hands the exam in.

import asyncio
import time

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import screen, title
from frontend.services import attempt_service
from frontend.services.api import ApiError


def fmt(seconds):  # 125 -> "02:05"
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def starting_screen(page, exam, on_started, on_back):
    """Shown for a moment after 'Start exam'. on_started(exam, attempt) opens the quiz."""
    message, say = banner(page)
    spinner = ft.ProgressRing(width=22, height=22)
    back_button = ft.OutlinedButton("Back", icon=ft.Icons.ARROW_BACK, visible=False, on_click=lambda e: on_back())

    async def start():
        problem, attempt = None, None
        try:
            attempt = await attempt_service.start_attempt(exam.get("id"), exam)
        except ApiError as error:
            problem = str(error)
        if problem:
            spinner.visible, back_button.visible = False, True
            say("error", problem)
            return
        on_started(exam, attempt)

    page.run_task(start)
    return screen(title("Starting your exam", str(exam.get("title", ""))), message,
                  card(ft.Row([spinner, ft.Text("Getting your questions...")], spacing=12), padding=24), back_button)


def quiz_screen(page, nav, exam, attempt, on_submit):
    """attempt comes from attempt_service.start_attempt(). on_submit(exam, attempt, notice) is called when the
    exam has been handed in."""
    questions = attempt["questions"]
    attempt_id = attempt["id"]
    answers = {}     # {question index: the option text chosen or the text written}
    chosen_ids = {}  # {question index: the id of the option chosen}
    dirty = set()    # written answers that have not reached the server yet
    state = {"index": 0, "running": True, "submitting": False, "left": attempt["seconds"]}
    message, say = banner(page)

    # ---------- top bar: timer and auto-save ----------
    timer = ft.Text(fmt(state["left"]), size=22, weight=ft.FontWeight.BOLD)
    saved_icon = ft.Icon(ft.Icons.CLOUD_DONE, size=18, color=GREY)
    saved_text = ft.Text("Answers are saved automatically", size=12, color=GREY)

    async def save(index):  # send one answer to the server
        question = questions[index]
        saved_icon.icon, saved_icon.color, saved_text.value = ft.Icons.CLOUD_SYNC, GREY, "Saving..."
        page.update()
        problem = None
        try:
            if question["options"]:
                await attempt_service.save_answer(attempt_id, question["id"], option_id=chosen_ids.get(index))
            else:
                await attempt_service.save_answer(attempt_id, question["id"], text=answers.get(index, ""))
        except ApiError as error:
            problem = str(error)
        if problem:  # it stays in "dirty" and is tried again when the exam is submitted
            dirty.add(index)
            saved_icon.icon, saved_icon.color = ft.Icons.CLOUD_OFF, ft.Colors.ERROR
            saved_text.value = f"Not saved: {problem}"
        else:
            dirty.discard(index)
            saved_icon.icon, saved_icon.color = ft.Icons.CLOUD_DONE, ft.Colors.GREEN
            saved_text.value = f"Answer saved at {time.strftime('%H:%M:%S')}"
        page.update()

    # ---------- the question and the navigator ----------
    question_area = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)
    navigator = ft.Row(spacing=8, run_spacing=8, wrap=True)
    previous_button = ft.OutlinedButton("Previous", icon=ft.Icons.ARROW_BACK)
    next_button = ft.OutlinedButton("Next", icon=ft.Icons.ARROW_FORWARD)

    def go_to(i):
        if state["index"] in dirty:  # leaving a written answer: send it first
            page.run_task(save, state["index"])
        state["index"] = i
        render()
        page.update()

    def choose(option):  # a multiple-choice answer
        index = state["index"]
        answers[index] = option["text"]
        chosen_ids[index] = option["id"]
        render()
        page.update()
        page.run_task(save, index)

    def typed(e):  # a written answer: remember it now, send it when the box loses focus
        index = state["index"]
        answers[index] = e.control.value
        dirty.add(index)

    def left_box(e):
        if state["index"] in dirty:
            page.run_task(save, state["index"])

    def render():
        i = state["index"]
        q = questions[i]
        answered = answers.get(i, "")
        question_area.controls = [
            ft.Text(f"Question {i + 1} of {len(questions)} · {q['marks']} marks", color=GREY),
            ft.Text(q["text"], size=20, weight=ft.FontWeight.BOLD)]
        if q["options"]:
            for letter, option in zip("ABCDE", q["options"]):
                picked = option["text"] == answered
                question_area.controls.append(ft.Container(
                    ft.Row([ft.Text(letter, weight=ft.FontWeight.BOLD, width=24), ft.Text(option["text"], expand=True),
                            ft.Icon(ft.Icons.CHECK_CIRCLE, color=ft.Colors.TEAL, visible=picked)]),
                    padding=14, border_radius=10, ink=True, on_click=lambda e, option=option: choose(option),
                    bgcolor=ft.Colors.TEAL_100 if picked else None,
                    border=ft.Border.all(2 if picked else 1, ft.Colors.TEAL if picked else GREY)))
        else:
            question_area.controls.append(ft.TextField(
                label="Your answer", value=answered, multiline=True, min_lines=5, max_lines=8,
                on_change=typed, on_blur=left_box))

        navigator.controls = []
        for n in range(len(questions)):
            current, done = n == i, n in answers and answers[n].strip() != ""
            navigator.controls.append(ft.Container(
                ft.Text(str(n + 1), weight=ft.FontWeight.BOLD,
                        color=ft.Colors.WHITE if current else (ft.Colors.BLACK if done else None)),
                width=40, height=40, border_radius=20, alignment=ft.Alignment.CENTER, ink=True,
                on_click=lambda e, n=n: go_to(n),
                bgcolor=ft.Colors.TEAL if current else (ft.Colors.TEAL_100 if done else None),
                border=ft.Border.all(1, ft.Colors.TEAL if (current or done) else GREY)))
        previous_button.disabled = i == 0
        next_button.disabled = i == len(questions) - 1

    previous_button.on_click = lambda e: go_to(state["index"] - 1)
    next_button.on_click = lambda e: go_to(state["index"] + 1)

    # ---------- submitting ----------
    async def finish(notice=None):
        if state["submitting"]:
            return
        state["submitting"], state["running"] = True, False
        saved_icon.icon, saved_icon.color, saved_text.value = ft.Icons.CLOUD_SYNC, GREY, "Submitting..."
        page.update()
        for index in sorted(dirty):  # send any written answer that is still waiting
            await save(index)
        problem = None
        try:
            await attempt_service.submit_attempt(attempt_id)
        except ApiError as error:
            problem = str(error)
        if problem:
            state["submitting"] = False
            say("error", f"Could not submit: {problem}")
            return
        on_submit(exam, attempt, notice)

    def ask_to_submit():
        left = len(questions) - sum(1 for n in range(len(questions)) if answers.get(n, "").strip())
        warning = f"{left} question(s) are still unanswered. " if left else ""

        def confirm(e):
            page.pop_dialog()
            page.run_task(finish)

        page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Submit exam?"),
            content=ft.Text(f"{warning}You cannot change your answers after submitting."),
            actions=[ft.TextButton("Keep working", on_click=lambda e: page.pop_dialog()),
                     ft.FilledButton("Submit", on_click=confirm)]))

    # ---------- the countdown (the server decides the real deadline) ----------
    async def tick():
        # asked here (not earlier) because the screen is not on the page until this task starts
        nav["on_leave"](lambda: state.update(running=False))  # stop the timer if the student leaves
        try:
            while state["running"] and state["left"] > 0:
                await asyncio.sleep(1)
                if not state["running"]:
                    return
                state["left"] -= 1
                timer.value = fmt(state["left"])
                timer.color = ft.Colors.ERROR if state["left"] <= 60 else None
                page.update()
            if state["running"]:  # the time is up
                await finish("Time is up. Your answers were submitted automatically.")
        except Exception:  # the window was closed or the user logged out
            state["running"] = False

    render()
    page.run_task(tick)
    return ft.Column([
        ft.Row([ft.Column([ft.Text(str(exam.get("title", "Exam")), size=22, weight=ft.FontWeight.BOLD),
                           ft.Row([saved_icon, saved_text], spacing=6)], spacing=2),
                card(ft.Row([ft.Icon(ft.Icons.TIMER), timer], spacing=8),
                     padding=ft.Padding.symmetric(horizontal=16, vertical=8))],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        message,
        ft.Row([card(question_area, padding=24, expand=True),
                card(ft.Column([ft.Text("Questions", weight=ft.FontWeight.BOLD), navigator,
                                ft.Text("Filled = answered", size=12, color=GREY)], spacing=12), padding=20, width=240)],
               spacing=16, expand=True, vertical_alignment=ft.CrossAxisAlignment.STRETCH),
        ft.Row([previous_button, next_button, ft.Container(expand=True),
                ft.FilledButton("Submit exam", icon=ft.Icons.SEND, on_click=ask_to_submit)], spacing=10),
    ], spacing=16, expand=True)