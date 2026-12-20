# question_bank_screen.py: the teacher's saved questions, loaded from the server (GET /api/v1/questions).

import flet as ft

from frontend.components.question_card import question_card
from frontend.components.ui import GREY, banner
from frontend.components.widgets import dropdown, screen, title
from frontend.services import question_service
from frontend.services.api import ApiError


def question_bank_screen(page):
    everything = []  # all the questions we loaded from the server

    message, say = banner(page)  # red message box for errors
    status = ft.Text("", color=GREY)
    spinner = ft.ProgressRing(width=18, height=18, visible=False)
    question_list = ft.Column(spacing=12)

    # ---------- filters (they work on the questions we already loaded) ----------
    def show(e=None):
        text = search.value.strip().lower()
        shown = [q for q in everything
                 if (not text or text in q["text"].lower())
                 and type_filter.value in ("All types", q["type"])
                 and difficulty_filter.value in ("Any", q["difficulty"])
                 and topic_filter.value in ("All topics", q["topic"])]
        question_list.controls = [question_card(q, number=i + 1, actions=False) for i, q in enumerate(shown)]
        if everything and not shown:
            question_list.controls = [ft.Text("No question matches these filters.", color=GREY)]
        total = len(everything)
        status.value = "" if not total else (f"{total} questions" if len(shown) == total
                                              else f"{len(shown)} of {total} questions")
        page.update()

    search = ft.TextField(label="Search questions", prefix_icon=ft.Icons.SEARCH, expand=True, on_change=show)
    type_filter = dropdown("Type", ["All types", "MCQ", "True/False", "Short answer"], width=170, on_select=show)
    difficulty_filter = dropdown("Difficulty", ["Any", "Easy", "Medium", "Hard"], width=150, on_select=show)
    topic_filter = dropdown("Topic", ["All topics"], width=190, on_select=show)

    # ---------- loading ----------
    async def load():
        spinner.visible, message.visible = True, False
        status.value = "Loading your questions..."
        page.update()
        problem = None
        try:
            loaded = await question_service.list_questions()
        except ApiError as error:
            problem = str(error)
        spinner.visible = False

        if problem:
            status.value = ""
            say("error", problem)
            return
        everything[:] = loaded
        topics = sorted({q["topic"] for q in everything})
        topic_filter.options = [ft.DropdownOption(key=t, text=t) for t in ["All topics", *topics]]
        topic_filter.value = "All topics"
        if not everything:
            status.value = "You have no questions yet. Create one or generate some with AI."
            page.update()
            return
        show()

    page.run_task(load)  # starts loading as soon as the screen is on the page
    return screen(
        ft.Row([title("Question bank", "Your saved questions. Filter them and reuse them in exams."),
                ft.Container(expand=True), spinner,
                ft.IconButton(ft.Icons.REFRESH, tooltip="Reload", on_click=lambda e: page.run_task(load))]),
        message,
        ft.Row([search, type_filter, difficulty_filter, topic_filter], spacing=12),
        status,
        question_list)