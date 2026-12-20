# question_bank_screen.py: the teacher's saved questions, loaded from the server (GET /api/v1/questions).
# Each card has buttons to approve an AI draft, archive a question, or delete it (two clicks).

import flet as ft

from frontend.components.question_card import question_card
from frontend.components.ui import GREY, banner
from frontend.components.widgets import dropdown, screen, title
from frontend.services import question_service
from frontend.services.api import ApiError


def question_bank_screen(page):
    everything = []     # all the questions we loaded from the server
    confirming = set()  # questions where "Delete" was clicked once and is waiting for a second click

    message, say = banner(page)  # red message box for errors
    status = ft.Text("", color=GREY)
    spinner = ft.ProgressRing(width=18, height=18, visible=False)
    question_list = ft.Column(spacing=12)

    # ---------- the buttons on each card ----------
    def buttons_for(q):
        question_id, buttons = q["id"], []
        if q["status"] == "draft":  # AI questions start as drafts and must be approved before an exam uses them
            buttons.append(ft.FilledButton(
                "Approve", icon=ft.Icons.CHECK, on_click=lambda e: page.run_task(act, question_service.approve_question, question_id)))
        if q["status"] != "archived":
            buttons.append(ft.OutlinedButton(
                "Archive", icon=ft.Icons.ARCHIVE_OUTLINED, on_click=lambda e: page.run_task(act, question_service.archive_question, question_id)))
        if question_id in confirming:
            buttons.append(ft.FilledButton("Yes, delete", icon=ft.Icons.DELETE, bgcolor=ft.Colors.RED,
                                           on_click=lambda e: page.run_task(act, question_service.delete_question, question_id, True)))
            buttons.append(ft.OutlinedButton("Cancel", on_click=lambda e: ask_delete(question_id, False)))
        else:
            buttons.append(ft.OutlinedButton("Delete", icon=ft.Icons.DELETE_OUTLINE,
                                             on_click=lambda e: ask_delete(question_id, True)))
        return buttons

    def ask_delete(question_id, on):
        (confirming.add if on else confirming.discard)(question_id)
        show()

    # ---------- filters (they work on the questions we already loaded) ----------
    def show(e=None):
        statuses = sorted({q["status"] for q in everything if q["status"]})
        status_filter.options = [ft.DropdownOption(key="All statuses", text="All statuses"),
                                 *[ft.DropdownOption(key=s, text=s.capitalize()) for s in statuses]]
        text = search.value.strip().lower()
        shown = [q for q in everything
                 if (not text or text in q["text"].lower())
                 and type_filter.value in ("All types", q["type"])
                 and difficulty_filter.value in ("Any", q["difficulty"])
                 and topic_filter.value in ("All topics", q["topic"])
                 and status_filter.value in ("All statuses", q["status"])]
        question_list.controls = [question_card(q, number=i + 1, actions=buttons_for(q)) for i, q in enumerate(shown)]
        if everything and not shown:
            question_list.controls = [ft.Text("No question matches these filters.", color=GREY)]
        total = len(everything)
        status.value = "" if not total else (f"{total} questions" if len(shown) == total
                                              else f"{len(shown)} of {total} questions")
        page.update()

    search = ft.TextField(label="Search questions", prefix_icon=ft.Icons.SEARCH, expand=True, on_change=show,
                          border_radius=12)
    type_filter = dropdown("Type", ["All types", "MCQ", "True/False", "Short answer"], width=170, on_select=show)
    difficulty_filter = dropdown("Difficulty", ["Any", "Easy", "Medium", "Hard"], width=150, on_select=show)
    topic_filter = dropdown("Topic", ["All topics"], width=190, on_select=show)
    status_filter = dropdown("Status", ["All statuses"], width=170, on_select=show)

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

    # ---------- approve / archive / delete ----------
    async def act(call, question_id, remove=False):
        confirming.clear()
        message.visible = False
        page.update()
        problem, updated = None, None
        try:
            updated = await call(question_id)
        except ApiError as error:
            problem = str(error)
        if problem:
            say("error", problem)
            return
        if remove:  # deleted: take it out of the list
            everything[:] = [q for q in everything if q["id"] != question_id]
        elif updated:  # approved or archived: swap in the updated question (the filters stay as they are)
            everything[:] = [updated if q["id"] == question_id else q for q in everything]
        show()

    page.run_task(load)  # starts loading as soon as the screen is on the page
    return screen(
        ft.Row([title("Question bank", "Review AI drafts, then reuse your questions in exams."),
                ft.Container(expand=True), spinner,
                ft.IconButton(ft.Icons.REFRESH, tooltip="Reload", on_click=lambda e: page.run_task(load))]),
        message,
        ft.Row([search, type_filter, difficulty_filter, topic_filter, status_filter], spacing=12),
        status,
        question_list)