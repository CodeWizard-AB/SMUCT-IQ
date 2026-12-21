# exams_screen.py: create exams, then publish, close, archive, duplicate or delete them. All real data.

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import STATUS_COLORS, chip, screen, title
from frontend.pages.teacher.exam_results_screen import exam_results_screen
from frontend.services import course_service, exam_service, question_service
from frontend.services.api import ApiError

# status -> the button that moves the exam to its next step, and what that button does
NEXT_STEP = {"Draft": "Publish", "Scheduled": "Publish now", "Published": "Close", "Closed": "Archive"}
STEP_ACTION = {"Draft": exam_service.publish_exam, "Scheduled": exam_service.publish_exam,
               "Published": exam_service.close_exam, "Closed": exam_service.archive_exam}


def exams_screen(page, nav=None):  # nav lets a screen open another screen (see dashboard.py)
    message, say = banner(page)  # red message box for errors
    status = ft.Text("", color=GREY)
    spinner = ft.ProgressRing(width=18, height=18, visible=False)
    exam_list = ft.Column(spacing=12)
    search = ft.TextField(
        label="Search exams",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        on_submit=lambda e: page.run_task(load),
    )
    status_filter = ft.Dropdown(
        label="Status",
        value="all",
        width=180,
        options=[
            ft.DropdownOption(key="all", text="All statuses"),
            *[
                ft.DropdownOption(key=value, text=value.capitalize())
                for value in ("draft", "scheduled", "published", "closed", "archived")
            ],
        ],
    )
    course_filter = ft.Dropdown(
        label="Course",
        value="all",
        width=220,
        options=[ft.DropdownOption(key="all", text="All courses")],
    )
    exams = []          # the exams we loaded
    course_names = {}   # course id -> course name
    confirming = set()  # exams where "Delete" was clicked once and is waiting for a second click
    editing = set()     # draft exams whose "Edit questions" panel is open
    bank = []           # the teacher's question bank, loaded the first time a panel opens
    bank_loaded = {"done": False}

    def open_results(exam):  # show this exam's results screen in place of the list
        async def load_details():
            try:
                details = await exam_service.get_exam(exam["id"])
            except ApiError as error:
                say("error", str(error))
                nav["open"](exams_screen(page, nav))
                return
            nav["open"](
                exam_results_screen(
                    page,
                    details,
                    lambda: nav["open"](exams_screen(page, nav)),
                )
            )

        nav["open"](
            screen(
                title(exam["title"], "Loading the latest exam details..."),
                ft.ProgressRing(),
            )
        )
        page.run_task(load_details)

    # ---------- one row per exam ----------
    def exam_row(exam):
        info = [course_names.get(exam["course_id"], "Course"), f"{exam['duration']} min",
                f"{exam['total_marks']} marks", f"{exam['question_count']} questions"]
        if exam["starts_at"]:
            info.append(f"opens {exam_service.local_time(exam['starts_at'])}")
        exam_id = exam["id"]
        buttons = []
        step = NEXT_STEP.get(exam["status"])
        if step:
            buttons.append(ft.FilledButton(
                step, on_click=lambda e: page.run_task(act, STEP_ACTION[exam["status"]], exam_id)))
        if exam["status"] != "Draft" and nav is not None:
            buttons.append(ft.OutlinedButton("Results", icon=ft.Icons.BAR_CHART,
                                             on_click=lambda e: open_results(exam)))
        if exam["status"] == "Draft":
            buttons.append(ft.OutlinedButton("Edit questions", icon=ft.Icons.EDIT,
                                             on_click=lambda e: page.run_task(toggle_questions, exam_id)))
        buttons.append(ft.OutlinedButton(
            "Duplicate", icon=ft.Icons.COPY, on_click=lambda e: page.run_task(act, exam_service.duplicate_exam, exam_id)))
        if exam["status"] == "Draft":  # only drafts can be deleted, and it takes two clicks
            if exam_id in confirming:
                buttons.append(ft.FilledButton("Yes, delete", icon=ft.Icons.DELETE, bgcolor=ft.Colors.RED,
                                               on_click=lambda e: page.run_task(act, exam_service.delete_exam, exam_id)))
                buttons.append(ft.OutlinedButton("Cancel", on_click=lambda e: ask_delete(exam_id, False)))
            else:
                buttons.append(ft.OutlinedButton("Delete", icon=ft.Icons.DELETE_OUTLINE,
                                                 on_click=lambda e: ask_delete(exam_id, True)))
        top = ft.Row([ft.Column([ft.Row([ft.Text(exam["title"], weight=ft.FontWeight.BOLD),
                                               chip(exam["status"], STATUS_COLORS.get(exam["status"], GREY))],
                                              spacing=10),
                                       ft.Text(" · ".join(info), size=12, color=GREY)], spacing=2, expand=True),
                      ft.Row(buttons, spacing=8, wrap=True)], spacing=8)
        body = [top, questions_panel(exam)] if exam_id in editing and exam["status"] == "Draft" else [top]
        return card(ft.Column(body, spacing=12), padding=16)

    # ---------- "Edit questions": change marks, remove, or add questions in a draft exam ----------
    def questions_panel(exam):
        exam_id = exam["id"]
        rows = []
        for number, q in enumerate(exam["questions"], 1):
            marks_box = ft.TextField(label="Marks", value=str(q["marks"]), width=90, keyboard_type=ft.KeyboardType.NUMBER)
            rows.append(ft.Row([
                ft.Text(f"{number}. {q['text']}", expand=True), marks_box,
                ft.IconButton(ft.Icons.SAVE, tooltip="Save marks",
                              on_click=lambda e, q=q, box=marks_box: page.run_task(change_marks, exam_id, q, box)),
                ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Remove from this exam",
                              on_click=lambda e, q=q: page.run_task(change_exam, exam_service.remove_exam_question,
                                                                    exam_id, q["id"]))],
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        in_exam = {q["id"] for q in exam["questions"]}
        options = [ft.DropdownOption(key=b["id"], text=b["text"][:90] + ("..." if len(b["text"]) > 90 else "")
                                     + ("   [draft]" if b["status"] == "draft" else ""))
                   for b in bank if b["id"] not in in_exam and b["status"] != "archived"]
        pick = ft.Dropdown(label="Add a question from your bank", options=options, expand=True, border_radius=12)
        add_marks = ft.TextField(label="Marks", value="1", width=90, keyboard_type=ft.KeyboardType.NUMBER)
        add_button = ft.FilledButton("Add", icon=ft.Icons.ADD, on_click=lambda e: page.run_task(
            add_question, exam_id, pick, add_marks, len(exam["questions"]) + 1))
        return ft.Column([ft.Divider(), ft.Text("Questions in this exam", weight=ft.FontWeight.BOLD),
                          *(rows or [ft.Text("No questions in this exam yet.", color=GREY)]),
                          ft.Row([pick, add_marks, add_button], spacing=8)], spacing=8)

    async def toggle_questions(exam_id):
        if exam_id in editing:
            editing.discard(exam_id)
            render()
            return
        editing.add(exam_id)
        if not bank_loaded["done"]:
            try:
                bank[:] = await question_service.list_questions()
                bank_loaded["done"] = True
            except ApiError as error:
                say("error", str(error))
        render()

    async def change_exam(call, *args):  # add / change / remove a question: the server answers with the exam
        message.visible = False
        page.update()
        problem, updated = None, None
        try:
            updated = await call(*args)
        except ApiError as error:
            problem = str(error)
        if problem:
            say("error", problem)
            return
        exams[:] = [updated if e["id"] == updated["id"] else e for e in exams]
        render()

    async def change_marks(exam_id, q, box):
        if not box.value.strip().isdigit() or int(box.value) < 1:
            say("error", "Marks must be a whole number, 1 or more.")
            return
        await change_exam(exam_service.update_exam_question, exam_id, q["id"], int(box.value), q["position"])

    async def add_question(exam_id, pick, marks_box, position):
        if not pick.value:
            say("error", "Choose a question to add.")
            return
        if not marks_box.value.strip().isdigit() or int(marks_box.value) < 1:
            say("error", "Marks must be a whole number, 1 or more.")
            return
        await change_exam(exam_service.add_exam_question, exam_id, pick.value, int(marks_box.value), position)

    def render():
        exam_list.controls = [exam_row(exam) for exam in exams]
        status.value = f"{len(exams)} exams" if exams else "You have no exams yet. Create one from the menu."
        page.update()

    def ask_delete(exam_id, on):
        (confirming.add if on else confirming.discard)(exam_id)
        render()

    # ---------- loading and actions ----------
    async def load():
        spinner.visible, message.visible = True, False
        status.value = "Loading your exams..."
        page.update()
        problem = None
        try:
            courses = await course_service.list_courses()
            course_names.clear()
            course_names.update({course["id"]: course["name"] for course in courses})
            course_filter.options = [
                ft.DropdownOption(key="all", text="All courses"),
                *[
                    ft.DropdownOption(key=course["id"], text=course["name"])
                    for course in courses
                ],
            ]
            if course_filter.value not in {"all", *(course["id"] for course in courses)}:
                course_filter.value = "all"
            loaded = await exam_service.list_exams(
                search.value or "",
                status=None if status_filter.value == "all" else status_filter.value,
                course_id=None if course_filter.value == "all" else course_filter.value,
            )
        except ApiError as error:
            problem = str(error)
        spinner.visible = False
        if problem:
            status.value = ""
            say("error", problem)
            return
        exams[:] = loaded
        render()

    status_filter.on_select = lambda e: page.run_task(load)
    course_filter.on_select = lambda e: page.run_task(load)
    async def act(call, exam_id):  # run publish / close / archive / duplicate / delete, then reload the list
        confirming.clear()
        message.visible = False
        page.update()
        problem = None
        try:
            await call(exam_id)
        except ApiError as error:
            problem = str(error)
        if problem:
            say("error", problem)
            return
        await load()

    page.run_task(load)  # starts loading as soon as the screen is on the page
    return screen(
        ft.Row([title("Exams", "Publish, close, archive or copy your exams."),
                ft.Container(expand=True), spinner,
                ft.IconButton(ft.Icons.REFRESH, tooltip="Reload", on_click=lambda e: page.run_task(load))]),
        message,
        ft.Row(
            [
                search,
                ft.IconButton(
                    ft.Icons.SEARCH,
                    tooltip="Search",
                    on_click=lambda e: page.run_task(load),
                ),
                status_filter,
                course_filter,
            ],
            spacing=8,
        ),
        status,
        exam_list)


def create_exam_screen(page):
    message, say = banner(page)  # red / green message box
    status = ft.Text("Loading your questions...", color=GREY)
    summary = ft.Text("", color=GREY)
    picks = []  # one checkbox per question, filled in once the questions arrive
    pick_list = ft.Column(spacing=4)

    title_field = ft.TextField(label="Exam title", border_radius=12)
    description = ft.TextField(
        label="Description (optional)",
        multiline=True,
        min_lines=2,
        max_lines=4,
        border_radius=12,
    )
    course = ft.Dropdown(label="Course", expand=True, border_radius=12, options=[])
    duration = ft.TextField(label="Duration (minutes)", value="30", width=170, border_radius=12,
                            keyboard_type=ft.KeyboardType.NUMBER)
    pass_mark = ft.TextField(
        label="Pass mark (optional)",
        hint_text="Total marks",
        width=180,
        keyboard_type=ft.KeyboardType.NUMBER,
    )
    release_policy = ft.Dropdown(
        label="Release results",
        value="after_close",
        options=[
            ft.DropdownOption(key="after_close", text="After exam closes"),
            ft.DropdownOption(key="immediate", text="As soon as grading is complete"),
        ],
        expand=True,
    )
    show_answers = ft.Checkbox(
        label="Allow students to review correct answers after release",
        value=False,
    )
    instructions = ft.TextField(label="Instructions for students", multiline=True, min_lines=3, max_lines=5,
                                border_radius=12, hint_text="For example: answer all questions. No calculators.")
    opens = ft.TextField(label="Opens on (optional)", hint_text="2026-12-25 10:00", border_radius=12,
                         prefix_icon=ft.Icons.SCHEDULE, expand=True)
    closes = ft.TextField(label="Closes on (optional)", hint_text="2026-12-25 11:00", border_radius=12,
                          prefix_icon=ft.Icons.SCHEDULE, expand=True)
    draft_button = ft.OutlinedButton("Save as draft")
    publish_button = ft.FilledButton("Publish exam", icon=ft.Icons.PUBLISH)

    def marks_of(question):
        try:
            return max(1, int(question["marks"]))
        except (TypeError, ValueError):
            return 1

    def update_summary(e=None):
        chosen = [p.data for p in picks if p.value]
        summary.value = f"{len(chosen)} selected · {sum(marks_of(q) for q in chosen)} marks in total" if chosen else ""
        page.update()

    # ---------- load the questions and courses ----------
    async def load():
        problem = None
        try:
            questions = await question_service.list_questions()
            courses = await course_service.list_courses()
        except ApiError as error:
            problem = str(error)
        if problem:
            status.value = ""
            say("error", problem)
            return
        course.options = [ft.DropdownOption(key=c["id"], text=f"{c['name']} ({c['code']})" if c["code"] else c["name"])
                          for c in courses]
        course.value = courses[0]["id"] if courses else None
        picks[:] = [ft.Checkbox(label=q["text"] + ("   [draft]" if q["status"] == "draft" else ""),
                                data=q, on_change=update_summary) for q in questions]
        pick_list.controls = picks
        status.value = ("Pick the questions for this exam. Drafts may need approving first."
                        if picks else "Your question bank is empty. Create or generate questions first.")
        if not courses:
            say("error", "You have no courses yet. Create a course first.")
        page.update()

    # ---------- saving ----------
    async def save(publish):
        chosen = [p.data for p in picks if p.value]
        name = title_field.value.strip()
        if not name:
            say("error", "Please enter an exam title.")
            return
        if not course.value:
            say("error", "Please choose a course.")
            return
        if not duration.value.strip().isdigit() or int(duration.value) < 1:
            say("error", "Duration must be a whole number of minutes.")
            return
        if not chosen:
            say("error", "Pick at least one question.")
            return
        total_marks = sum(marks_of(question) for question in chosen)
        if pass_mark.value.strip():
            if not pass_mark.value.strip().isdigit():
                say("error", "Pass mark must be a whole number.")
                return
            if int(pass_mark.value) > total_marks:
                say("error", f"Pass mark cannot exceed the exam total ({total_marks}).")
                return
        try:
            starts, ends = exam_service.to_utc(opens.value), exam_service.to_utc(closes.value)
        except ValueError:
            say("error", "Write dates like 2026-12-25 10:00 (year-month-day hour:minute).")
            return
        if starts and ends and starts >= ends:
            say("error", "The closing time must be after the opening time.")
            return

        draft_button.disabled = publish_button.disabled = True
        message.visible = False
        page.update()
        problem, exam = None, None
        try:
            exam = await exam_service.create_exam(
                course.value, name, int(duration.value),
                [{"question_id": q["id"], "marks": marks_of(q)} for q in chosen],
                description=description.value.strip(),
                instructions=instructions.value.strip(),
                pass_mark=int(pass_mark.value) if pass_mark.value.strip() else None,
                result_release_policy=release_policy.value,
                show_correct_answers_after_release=show_answers.value)
            times = {key: value for key, value in (("starts_at", starts), ("ends_at", ends)) if value}
            if times:
                await exam_service.update_exam(exam["id"], **times)
            if publish:
                await exam_service.publish_exam(exam["id"])
        except ApiError as error:
            problem = str(error)
        draft_button.disabled = publish_button.disabled = False

        if problem:
            say("error", f"The exam was saved as a draft, but: {problem}" if exam else problem)
            return
        title_field.value = description.value = instructions.value = opens.value = closes.value = ""
        pass_mark.value = ""
        show_answers.value = False
        for pick in picks:
            pick.value = False
        say("success", "Exam published." if publish else "Draft saved. Find it in Exams.")
        update_summary()

    async def save_draft():
        await save(False)

    async def save_and_publish():
        await save(True)

    draft_button.on_click = save_draft
    publish_button.on_click = save_and_publish

    page.run_task(load)  # starts loading as soon as the screen is on the page
    return screen(
        title("Create an exam", "Set it up, pick questions from your bank, then save or publish."),
        message,
        card(ft.Column([
            title_field,
            description,
            ft.Row([course, duration], spacing=12),
            instructions,
            ft.Row([pass_mark, release_policy], spacing=12),
            show_answers,
            ft.Row([opens, closes], spacing=12),
            ft.Text("Questions", weight=ft.FontWeight.BOLD),
            status,
            pick_list,
            summary,
            ft.Row([draft_button, publish_button], alignment=ft.MainAxisAlignment.END),
        ], spacing=14), padding=24))