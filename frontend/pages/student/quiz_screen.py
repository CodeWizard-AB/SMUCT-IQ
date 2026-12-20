# quiz_screen.py: the exam itself: question, timer, auto-save, question navigator, submit.
#
#   [ exam title ]        [ saved ]            [ 29:41 ]
#   +--------------------------------+  +-----------+
#   |  Question 2 of 5               |  | 1 2 3 4 5 |  <- question navigator
#   |  ( ) option   ( ) option ...   |  +-----------+
#   +--------------------------------+
#   [Previous] [Next]                              [Submit exam]

import asyncio
import time

import flet as ft

from frontend.components.ui import GREY, card


def fmt(seconds):  # 125 -> "02:05"
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def quiz_screen(page, nav, exam, on_submit, seconds=None):
    """on_submit(exam, answers, notice) is called when the exam ends. seconds is only for testing."""
    questions = exam["questions"]
    answers = {}  # {question number: the option chosen or the text written}
    state = {"index": 0, "running": True, "left": seconds if seconds is not None else int(exam["minutes"] * 60)}

    # ---------- top bar: timer and auto-save ----------
    timer = ft.Text(fmt(state["left"]), size=22, weight=ft.FontWeight.BOLD)
    saved_icon = ft.Icon(ft.Icons.CLOUD_DONE, size=18, color=GREY)
    saved_text = ft.Text("Answers are saved automatically", size=12, color=GREY)

    def autosave():  # later this sends the answers to the server
        saved_text.value = f"All answers saved at {time.strftime('%H:%M:%S')}"
        saved_icon.color = ft.Colors.GREEN

    # ---------- the question and the navigator ----------
    question_area = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)
    navigator = ft.Row(spacing=8, run_spacing=8, wrap=True)
    previous_button = ft.OutlinedButton("Previous", icon=ft.Icons.ARROW_BACK)
    next_button = ft.OutlinedButton("Next", icon=ft.Icons.ARROW_FORWARD)

    def go_to(i):
        state["index"] = i
        render()
        page.update()

    def choose(option):  # a multiple-choice or true/false answer
        answers[state["index"]] = option
        autosave()
        render()
        page.update()

    def typed(e):  # a short answer, saved on every keystroke
        answers[state["index"]] = e.control.value
        autosave()
        page.update()

    def render():
        i = state["index"]
        q = questions[i]
        answered = answers.get(i, "")
        question_area.controls = [
            ft.Text(f"Question {i + 1} of {len(questions)} · {q['marks']} marks", color=GREY),
            ft.Text(q["text"], size=20, weight=ft.FontWeight.BOLD)]
        if q["options"]:
            for letter, option in zip("ABCDE", q["options"]):
                picked = option == answered
                question_area.controls.append(ft.Container(
                    ft.Row([ft.Text(letter, weight=ft.FontWeight.BOLD, width=24), ft.Text(option, expand=True),
                            ft.Icon(ft.Icons.CHECK_CIRCLE, color=ft.Colors.TEAL, visible=picked)]),
                    padding=14, border_radius=10, ink=True, on_click=lambda e, option=option: choose(option),
                    bgcolor=ft.Colors.TEAL_100 if picked else None,
                    border=ft.Border.all(2 if picked else 1, ft.Colors.TEAL if picked else GREY)))
        else:
            question_area.controls.append(ft.TextField(
                label="Your answer", value=answered, multiline=True, min_lines=5, max_lines=8, on_change=typed))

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
    def finish(notice=None):
        state["running"] = False
        on_submit(exam, answers, notice)

    def ask_to_submit():
        left = len(questions) - sum(1 for a in answers.values() if a.strip())
        warning = f"{left} question(s) are still unanswered. " if left else ""

        def confirm(e):
            page.pop_dialog()
            finish()

        page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Submit exam?"),
            content=ft.Text(f"{warning}You cannot change your answers after submitting."),
            actions=[ft.TextButton("Keep working", on_click=lambda e: page.pop_dialog()),
                     ft.FilledButton("Submit", on_click=confirm)]))

    # ---------- the countdown ----------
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
                finish("Time is up. Your answers were submitted automatically.")
        except Exception:  # the window was closed or the user logged out
            state["running"] = False

    render()
    page.run_task(tick)
    return ft.Column([
        ft.Row([ft.Column([ft.Text(exam["title"], size=22, weight=ft.FontWeight.BOLD),
                           ft.Row([saved_icon, saved_text], spacing=6)], spacing=2),
                card(ft.Row([ft.Icon(ft.Icons.TIMER), timer], spacing=8), padding=ft.Padding.symmetric(horizontal=16, vertical=8))],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ft.Row([card(question_area, padding=24, expand=True),
                card(ft.Column([ft.Text("Questions", weight=ft.FontWeight.BOLD), navigator,
                                ft.Text("Filled = answered", size=12, color=GREY)], spacing=12), padding=20, width=240)],
               spacing=16, expand=True, vertical_alignment=ft.CrossAxisAlignment.STRETCH),
        ft.Row([previous_button, next_button, ft.Container(expand=True),
                ft.FilledButton("Submit exam", icon=ft.Icons.SEND, on_click=ask_to_submit)], spacing=10),
    ], spacing=16, expand=True)
