# ai_generate_screen.py: generate questions with AI.  Layout from the sketch:
#
#   +-----------------------------+-----------------------------+
#   | 4 ways to give input        |  Generated questions        |
#   | + settings (number, type,   |  (each with answer,         |
#   |   difficulty, level ...)    |   explanation, marks ...)   |
#   |                             |   [Save to bank] [Generate] |
#   +-----------------------------+-----------------------------+
#
# Look only: no server yet, so Generate shows SAMPLE questions in the final shape.

import flet as ft

from frontend.components.question_card import question_card, sample_question
from frontend.components.ui import GREY, card
from frontend.components.widgets import dropdown

METHODS = [("topic", "Topic", ft.Icons.LIGHTBULB), ("text", "Text", ft.Icons.NOTES),
           ("file", "File", ft.Icons.UPLOAD_FILE), ("existing", "Existing", ft.Icons.COPY_ALL)]
FILE_TYPES = ["pdf", "docx", "txt", "png", "jpg", "jpeg"]


def ai_generate_screen(page):
    picker = ft.FilePicker()
    page.services.append(picker)  # the file chooser has to be registered with the page
    chosen = {"method": "topic", "file": None}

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
    subject = ft.TextField(label="Topic or subject", hint_text="Database normalization")
    marks = ft.TextField(label="Marks per question", value="1", expand=True,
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

    # ---------- right panel: generated questions + buttons ----------
    empty = ft.Column([ft.Icon(ft.Icons.QUIZ, size=48, color=GREY),
                       ft.Text("Your questions will appear here.", color=GREY)],
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8)
    question_list = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
                              alignment=ft.MainAxisAlignment.CENTER,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[empty])
    count_text = ft.Text("", color=GREY)
    hint = ft.Text("", color=ft.Colors.ERROR)

    def generate():
        method = chosen["method"]
        problem = {"topic": "" if prompt.value.strip() else "Describe what you want first.",
                   "text": "" if notes.value.strip() else "Paste your notes first.",
                   "file": "" if chosen["file"] else "Choose a file first.",
                   "existing": "" if existing.value.strip() else "Paste your existing questions first."}[method]
        if problem:
            hint.value = problem
            page.update()
            return
        hint.value = ""
        total = int(count.value)
        topic = subject.value.strip() or "your topic"
        mark = int(marks.value) if marks.value.strip().isdigit() else 1
        question_list.alignment = ft.MainAxisAlignment.START
        question_list.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
        question_list.controls = [
            ft.Text("Preview only. The real questions will come from the server.", color=GREY, size=12),
            *[question_card(sample_question(n, qtype.value, difficulty.value, topic, mark, int(option_count.value)), n)
              for n in range(1, total + 1)]]
        count_text.value = f"{total} questions"
        page.update()

    questions = card(ft.Column([
        ft.Row([ft.Text("Generated questions", size=20, weight=ft.FontWeight.BOLD), count_text],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        question_list,
        ft.Row([hint,
                ft.OutlinedButton("Save to question bank", icon=ft.Icons.SAVE),
                ft.FilledButton("Generate questions", icon=ft.Icons.AUTO_AWESOME, on_click=generate)],
               alignment=ft.MainAxisAlignment.END),
    ], spacing=12, expand=True), padding=24, expand=6)

    return ft.Row([settings, questions], spacing=16, expand=True,
                  vertical_alignment=ft.CrossAxisAlignment.STRETCH)
