# question_bank_screen.py: the teacher's saved questions, loaded from the server (GET /api/v1/questions).
# Each card has buttons to approve an AI draft, edit, archive, or delete (two clicks).
# Tick the boxes on the left to delete many questions at once.

import flet as ft

from frontend.components.question_card import question_card
from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import dropdown, screen, title
from frontend.services import question_service
from frontend.services.api import ApiError

LETTERS = "ABCDE"


def question_bank_screen(page):
    everything = []     # all the questions we loaded from the server
    confirming = set()  # questions where "Delete" was clicked once and is waiting for a second click
    editing = set()     # questions whose edit form is open
    selected = set()    # questions ticked for "Delete selected"
    shown_ids = []      # the questions the filters currently show (for "Select all shown")
    state = {"bulk": False}  # True after "Delete selected" was clicked once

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
        buttons.append(
            ft.OutlinedButton(
                "Edit",
                icon=ft.Icons.EDIT,
                on_click=lambda e: page.run_task(open_edit, question_id),
            )
        )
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

    # ---------- the edit form (it replaces the card while it is open) ----------
    async def open_edit(question_id):
        try:
            question = await question_service.get_question(question_id)
        except ApiError as error:
            say("error", str(error))
            return
        everything[:] = [
            question if item["id"] == question_id else item for item in everything
        ]
        editing.add(question_id)
        show()

    def close_edit(question_id):
        editing.discard(question_id)
        show()

    def edit_form(q):
        text = ft.TextField(label="Question text", value=q["text"], multiline=True, min_lines=2, max_lines=5)
        difficulty = dropdown("Difficulty", ["Easy", "Medium", "Hard"], q["difficulty"])
        topic = ft.TextField(label="Topic", value=q["topic"], expand=True)
        marks = ft.TextField(label="Marks", value=str(q["marks"]), width=120, keyboard_type=ft.KeyboardType.NUMBER)
        old_explanation = "" if q["explanation"] == "No explanation." else q["explanation"]
        explanation = ft.TextField(label="Explanation", value=old_explanation, multiline=True, min_lines=2, max_lines=4)

        boxes = [ft.TextField(label=f"Option {LETTERS[i]}", value=o) for i, o in enumerate(q["options"])] \
            if q["type"] == "MCQ" else []
        letters = list(LETTERS[:len(boxes)])
        current = LETTERS[q["options"].index(q["correct"])] if q["correct"] in q["options"] and boxes else None
        correct_letter = dropdown("Correct answer", letters or ["A"], current)
        correct_tf = dropdown("Correct answer", ["True", "False"], q["correct"] if q["correct"] in ("True", "False") else "True")
        model = ft.TextField(label="Model answer", value=q["correct"], multiline=True, min_lines=2, max_lines=4)

        def build():
            """The changed answer part: (options or None, correct_answer). Raises ValueError with a message."""
            if q["type"] == "MCQ":
                filled = [(LETTERS[i], box.value.strip()) for i, box in enumerate(boxes) if box.value.strip()]
                if len(filled) < 2:
                    raise ValueError("Keep at least two options.")
                answer = dict(filled).get(correct_letter.value)
                if not answer:
                    raise ValueError(f"Option {correct_letter.value} is empty. Choose a filled option as the answer.")
                return [
                    {
                        "option_text": option_text,
                        "is_correct": letter == correct_letter.value,
                    }
                    for letter, option_text in filled
                ], answer
            if q["type"] == "True/False":
                return [{"option_text": v, "is_correct": v == correct_tf.value} for v in ("True", "False")], correct_tf.value
            if not model.value.strip():
                raise ValueError("Write the model answer.")
            return None, model.value.strip()

        async def save():
            if not text.value.strip():
                say("error", "The question text can't be empty.")
                return
            if not marks.value.strip().isdigit() or not 1 <= int(marks.value) <= 100:
                say("error", "Marks must be a whole number between 1 and 100.")
                return
            try:
                new_options, answer = build()
            except ValueError as error:
                say("error", str(error))
                return
            fields = {"question_text": text.value.strip(), "difficulty": difficulty.value.lower(),
                      "topic": topic.value.strip() or "General", "explanation": explanation.value.strip(),
                      "marks": int(marks.value),
                      "correct_answer": answer}
            if new_options is not None:
                fields["options"] = new_options
            message.visible = False
            page.update()
            problem, updated = None, None
            try:
                updated = await question_service.update_question(q["id"], fields)
            except ApiError as error:
                problem = str(error)
            if problem:
                say("error", problem)
                return
            everything[:] = [updated if item["id"] == q["id"] else item for item in everything]
            editing.discard(q["id"])
            refresh_topics()
            show()

        answer_part = (ft.Column([*boxes, correct_letter], spacing=12) if q["type"] == "MCQ"
                       else ft.Column([correct_tf]) if q["type"] == "True/False" else model)
        return card(ft.Column([
            ft.Text("Edit question", weight=ft.FontWeight.BOLD, size=16),
            ft.Text(f"Type: {q['type']} (the type can't be changed)", size=12, color=GREY),
            text, answer_part, explanation,
            ft.Row([difficulty, topic, marks], spacing=12),
            ft.Row([ft.OutlinedButton("Cancel", on_click=lambda e: close_edit(q["id"])),
                    ft.FilledButton("Save changes", icon=ft.Icons.SAVE, on_click=save)],
                   alignment=ft.MainAxisAlignment.END, spacing=8),
        ], spacing=12), padding=16)

    # ---------- ticking questions and "Delete selected" ----------
    selected_text = ft.Text("", color=GREY)
    select_all_button = ft.TextButton("Select all shown", on_click=lambda e: select_all())
    clear_button = ft.TextButton("Clear selection", visible=False, on_click=lambda e: clear_selection())
    bulk_button = ft.OutlinedButton("Delete selected", icon=ft.Icons.DELETE_OUTLINE, visible=False,
                                    on_click=lambda e: ask_bulk(True))
    bulk_yes = ft.FilledButton("Yes, delete them", icon=ft.Icons.DELETE, bgcolor=ft.Colors.RED,
                               on_click=lambda e: page.run_task(bulk_delete))
    bulk_no = ft.OutlinedButton("Cancel", on_click=lambda e: ask_bulk(False))
    sure_row = ft.Row([bulk_yes, bulk_no], spacing=8, visible=False)
    bulk_bar = ft.Row([select_all_button, clear_button, selected_text, ft.Container(expand=True), bulk_button, sure_row],
                      spacing=8, visible=False)

    def refresh_bar():
        selected.intersection_update(q["id"] for q in everything)
        count = len(selected)
        selected_text.value = f"{count} selected" if count else ""
        clear_button.visible = count > 0
        bulk_button.visible = count > 0 and not state["bulk"]
        bulk_button.text = f"Delete selected ({count})"
        sure_row.visible = count > 0 and state["bulk"]
        bulk_yes.text = f"Yes, delete {count}"
        bulk_bar.visible = bool(shown_ids) or count > 0

    def toggle(question_id, on):
        (selected.add if on else selected.discard)(question_id)
        state["bulk"] = False
        refresh_bar()
        page.update()

    def select_all():
        selected.update(shown_ids)
        state["bulk"] = False
        show()

    def clear_selection():
        selected.clear()
        state["bulk"] = False
        show()

    def ask_bulk(on):
        state["bulk"] = on
        refresh_bar()
        page.update()

    async def bulk_delete():
        ids = list(selected)
        message.visible = False
        page.update()
        problem = None
        try:
            await question_service.bulk_delete_questions(ids)
        except ApiError as error:
            problem = str(error)
        state["bulk"] = False
        if problem:
            say("error", problem)
            refresh_bar()
            page.update()
            return
        everything[:] = [q for q in everything if q["id"] not in ids]
        selected.clear()
        refresh_topics()
        show()

    # ---------- filters (they work on the questions we already loaded) ----------
    def refresh_topics():
        topics = sorted({q["topic"] for q in everything})
        topic_filter.options = [ft.DropdownOption(key=t, text=t) for t in ["All topics", *topics]]
        if topic_filter.value not in ["All topics", *topics]:
            topic_filter.value = "All topics"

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
        shown_ids[:] = [q["id"] for q in shown]

        def row_for(q, number):
            if q["id"] in editing:
                return edit_form(q)
            box = ft.Checkbox(value=q["id"] in selected, on_change=lambda e, i=q["id"]: toggle(i, e.control.value))
            return ft.Row([box, ft.Container(question_card(q, number=number, actions=buttons_for(q)), expand=True)],
                          spacing=4, vertical_alignment=ft.CrossAxisAlignment.START)

        question_list.controls = [row_for(q, i + 1) for i, q in enumerate(shown)]
        if everything and not shown:
            question_list.controls = [ft.Text("No question matches these filters.", color=GREY)]
        total = len(everything)
        status.value = "" if not total else (f"{total} questions" if len(shown) == total
                                              else f"{len(shown)} of {total} questions")
        refresh_bar()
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
        editing.clear()
        selected.clear()
        refresh_topics()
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
            selected.discard(question_id)
            editing.discard(question_id)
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
        bulk_bar,
        question_list)