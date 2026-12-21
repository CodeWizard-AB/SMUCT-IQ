# ai_generate_screen.py: generate questions with AI.  Layout from the sketch:
#
#   +-----------------------------+-----------------------------+
#   | 4 ways to give input        |  Generated questions        |
#   | + settings (number, type,   |  (each with answer,         |
#   |   difficulty, level ...)    |   explanation, marks ...)   |
#   |                             |              [Generate]     |
#   +-----------------------------+-----------------------------+
#
# Generate sends the request to POST /api/v1/generation/questions, waits for the job to finish, then shows
# the new questions. The server saves them to the question bank as drafts.
# The File method uploads the chosen file to POST /api/v1/generation/questions/file (desktop app only).

import flet as ft

from frontend.components.question_card import question_card
from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, dropdown
from frontend.services import generation_file_service, generation_service, question_service
from frontend.services.api import ApiError

METHODS = [("topic", "Topic", ft.Icons.LIGHTBULB), ("text", "Text", ft.Icons.NOTES),
           ("file", "File", ft.Icons.UPLOAD_FILE), ("existing", "Existing", ft.Icons.COPY_ALL)]
FILE_TYPES = ["pdf", "docx", "txt", "png", "jpg", "jpeg"]


def ai_generate_screen(page):
    picker = ft.FilePicker()
    page.services.append(picker)  # the file chooser has to be registered with the page
    chosen = {"method": "topic", "file": None, "path": None}
    message, say = banner(page)  # red message box for errors

    # ---------- the 4 ways to give input ----------
    prompt = ft.TextField(label="Describe what you want", multiline=True, min_lines=4, max_lines=6,
                          hint_text="Generate 10 MCQ questions on database normalization for university students.")
    notes = ft.TextField(label="Lecture notes or learning material", multiline=True, min_lines=8, max_lines=10,
                         hint_text="Paste your lecture notes here.")
    existing = ft.TextField(label="Existing questions or question bank", multiline=True, min_lines=8, max_lines=10,
                            hint_text="Paste your questions. The AI writes new variations of them.")

    upload_icon = ft.Icon(ft.Icons.UPLOAD_FILE, size=40, color=ft.Colors.TEAL)
    upload_title = ft.Text("Click to choose a file", weight=ft.FontWeight.BOLD)
    upload_note = ft.Text("PDF, DOCX, TXT, or an image that contains text", color=GREY, size=12)

    async def choose_file():
        files = await picker.pick_files(file_type=ft.FilePickerFileType.CUSTOM, allowed_extensions=FILE_TYPES)
        if not files:  # they closed the window without choosing
            return
        chosen["file"] = files[0].name
        chosen["path"] = files[0].path  # None when the app runs in a web browser
        upload_icon.icon, upload_icon.color = ft.Icons.DESCRIPTION, ft.Colors.GREEN
        upload_title.value = files[0].name
        upload_note.value = "Click to choose a different file"
        hint.value = ""
        page.update()

    upload_box = ft.Container(
        ft.Column([upload_icon, upload_title, upload_note], spacing=4,
                  horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        padding=28, border_radius=12, border=ft.Border.all(1, GREY),
        alignment=ft.Alignment.CENTER, ink=True, on_click=choose_file)

    INPUTS = {"topic": prompt, "text": notes, "file": upload_box, "existing": existing}
    input_area = ft.Container(prompt)
    method_buttons = {}

    def pick_method(key):  # show the input for this method and highlight its button
        chosen["method"] = key
        input_area.content = INPUTS[key]
        for k, button in method_buttons.items():
            button.bgcolor = ft.Colors.TEAL_100 if k == key else None
            button.content.controls[1].color = ft.Colors.BLACK if k == key else None
        page.update()

    for key, name, icon in METHODS:
        method_buttons[key] = ft.Container(
            ft.Row([ft.Icon(icon, size=18), ft.Text(name)], spacing=6, tight=True),
            padding=ft.Padding.symmetric(horizontal=12, vertical=8), border_radius=20,
            border=ft.Border.all(1, GREY), ink=True, on_click=lambda e, key=key: pick_method(key))
    method_buttons["topic"].bgcolor = ft.Colors.TEAL_100
    method_buttons["topic"].content.controls[1].color = ft.Colors.BLACK

    # ---------- what the teacher controls ----------
    count = dropdown("Number of questions", ["5", "10", "15", "20", "25"], "10")
    qtype = dropdown("Question type", ["MCQ", "True/False", "Short answer"])
    difficulty = dropdown("Difficulty", ["Easy", "Medium", "Hard"], "Medium")
    level = dropdown("Educational level", ["School", "College", "University", "Professional"], "University")
    subject = ft.TextField(label="Topic or subject", hint_text="Database normalization", border_radius=12)
    marks = ft.TextField(label="Marks per question", value="1", expand=True, border_radius=12,
                         keyboard_type=ft.KeyboardType.NUMBER)
    language = dropdown("Language", ["English", "Bangla"])
    option_count = dropdown("Number of MCQ options", ["2", "3", "4", "5"], "4")

    def type_changed():  # the "number of options" only makes sense for MCQ
        option_count.visible = qtype.value == "MCQ"
        page.update()

    qtype.on_select = type_changed

    settings = card(ft.Column([
        ft.Text("1. How do you want to give the input?", weight=ft.FontWeight.BOLD),
        ft.Row(list(method_buttons.values()), spacing=8, run_spacing=8, wrap=True),
        input_area,
        ft.Text("2. What should the questions be like?", weight=ft.FontWeight.BOLD),
        subject,
        ft.Row([count, qtype], spacing=12),
        ft.Row([difficulty, level], spacing=12),
        ft.Row([marks, language], spacing=12),
        option_count,
    ], spacing=14, scroll=ft.ScrollMode.AUTO, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        padding=24, expand=5)

    # ---------- right panel: generated questions + button ----------
    empty = ft.Column([ft.Icon(ft.Icons.QUIZ, size=48, color=GREY),
                       ft.Text("Your questions will appear here.", color=GREY)],
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8)
    question_list = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
                              alignment=ft.MainAxisAlignment.CENTER,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[empty])
    count_text = ft.Text("", color=GREY)
    hint = ft.Text("", color=ft.Colors.ERROR)
    spinner = ft.ProgressRing(width=18, height=18, visible=False)
    generate_button = ft.FilledButton("Generate questions", icon=ft.Icons.AUTO_AWESOME)
    jobs_status = ft.Text("Loading recent jobs...", color=GREY)
    jobs_list = ft.Column(spacing=8)

    async def show_job(job_id):
        try:
            job = await generation_service.get_job(job_id)
        except ApiError as error:
            say("error", str(error))
            return
        files = job.get("files") or []
        details = [
            ft.Text(f"Status: {job.get('status', 'unknown').replace('_', ' ').capitalize()}"),
            ft.Text(f"Questions requested: {job.get('question_count', 0)}"),
            ft.Text(f"Questions generated: {job.get('generated_count', 0)}"),
            ft.Text(f"Created: {job.get('created_at', '')}"),
        ]
        if job.get("error_message"):
            details.append(ft.Text(f"Error: {job['error_message']}", color=ft.Colors.ERROR))
        if files:
            details.append(ft.Text("Uploaded files", weight=ft.FontWeight.BOLD))
            details.extend(ft.Text(f"{file['filename']} · {file['size_bytes']:,} bytes") for file in files)
        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Generation job"),
                content=ft.Column(details, tight=True, scroll=ft.ScrollMode.AUTO),
                actions=[ft.TextButton("Close", on_click=lambda e: page.pop_dialog())],
            )
        )

    async def refresh_jobs():
        try:
            jobs = await generation_service.list_jobs()
        except ApiError as error:
            jobs_status.value = ""
            jobs_list.controls = []
            say("error", str(error))
            return
        jobs_status.value = f"{len(jobs)} recent job{'s' if len(jobs) != 1 else ''}"
        jobs_list.controls = [
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text(
                                job.get("topic") or f"{job.get('input_type', 'AI')} generation",
                                weight=ft.FontWeight.BOLD,
                            ),
                            ft.Text(
                                f"{job.get('generated_count', 0)} / "
                                f"{job.get('question_count', 0)} questions",
                                size=12,
                                color=GREY,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    chip(
                        str(job.get("status") or "unknown").replace("_", " ").capitalize(),
                        ft.Colors.GREEN
                        if job.get("status") == "completed"
                        else ft.Colors.RED
                        if job.get("status") == "failed"
                        else ft.Colors.BLUE,
                    ),
                    ft.TextButton(
                        "Details",
                        on_click=lambda e, job_id=job["id"]: page.run_task(
                            show_job,
                            job_id,
                        ),
                    ),
                ],
                spacing=8,
            )
            for job in jobs[:5]
        ]
        if not jobs:
            jobs_list.controls = [ft.Text("No generation jobs yet.", color=GREY)]
        page.update()

    def show_questions(items, note):  # fill the right panel with the new questions
        question_list.alignment = ft.MainAxisAlignment.START
        question_list.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
        if items:
            question_list.controls = [
                ft.Text(note, color=GREY, size=12),
                *[question_card(q, number=n, actions=False) for n, q in enumerate(items, 1)]]
        else:
            question_list.controls = [ft.Text(note, color=GREY)]
        count_text.value = f"{len(items)} questions" if items else ""

    async def generate():
        method = chosen["method"]
        problem = {"topic": "" if prompt.value.strip() else "Describe what you want first.",
                   "text": "" if notes.value.strip() else "Paste your notes first.",
                   "file": "" if chosen["file"] else "Choose a file first.",
                   "existing": "" if existing.value.strip() else "Paste your existing questions first."}[method]
        if problem:
            hint.value = problem
            page.update()
            return
        if method == "file" and not chosen["path"]:
            hint.value = "Can't read that file. File upload works in the desktop app, not in a browser."
            page.update()
            return
        hint.value, message.visible = "", False
        generate_button.disabled, spinner.visible = True, True
        count_text.value = "Generating..."
        page.update()

        def progress(state):  # shown while we wait for the job
            count_text.value = f"Generating... ({state})" if state else "Generating..."
            page.update()

        problem, new_questions = None, []
        try:
            send = generation_service.generate
            if method == "file":
                send = lambda *args, **kwargs: generation_file_service.generate_from_file(chosen["path"], **kwargs)
            job = await send(
                method,
                topic=subject.value.strip() or (prompt.value.strip()[:100] if method == "topic" else ""),
                text=notes.value.strip() if method == "text" else existing.value.strip() if method == "existing" else "",
                instructions=prompt.value.strip() if method == "topic" else (
                    "Write new variations of these existing questions." if method == "existing" else ""),
                count=int(count.value), qtype=qtype.value, difficulty=difficulty.value, level=level.value,
                marks=int(marks.value) if marks.value.strip().isdigit() else 1, language=language.value,
                options=int(option_count.value))
            job = await generation_service.wait_for_job(job, on_status=progress)
            everything = await question_service.list_questions()  # the new ones are saved in the bank
            new_questions = [q for q in everything if q["job_id"] == job["id"]]
        except ApiError as error:
            problem = str(error)

        generate_button.disabled, spinner.visible = False, False
        if problem:
            count_text.value = ""
            say("error", problem)
            return
        show_questions(new_questions,
                       "Saved to your question bank as drafts. Review them there before using them in an exam."
                       if new_questions else
                       "The job finished, but no questions were found for it. Check your question bank.")
        await refresh_jobs()
        page.update()

    generate_button.on_click = generate

    questions = card(ft.Column([
        ft.Row([ft.Text("Generated questions", size=20, weight=ft.FontWeight.BOLD), ft.Container(expand=True),
                spinner, count_text]),
        message,
        question_list,
        ft.Row([hint, generate_button], alignment=ft.MainAxisAlignment.END),
        ft.Divider(),
        ft.Row(
            [
                ft.Text("Recent generations", weight=ft.FontWeight.BOLD, expand=True),
                ft.IconButton(
                    ft.Icons.REFRESH,
                    tooltip="Refresh generation history",
                    on_click=lambda e: page.run_task(refresh_jobs),
                ),
            ]
        ),
        jobs_status,
        jobs_list,
    ], spacing=12, expand=True), padding=24, expand=6)

    page.run_task(refresh_jobs)
    return ft.Row([settings, questions], spacing=16, expand=True,
                  vertical_alignment=ft.CrossAxisAlignment.STRETCH)