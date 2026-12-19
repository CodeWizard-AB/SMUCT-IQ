import flet as ft

from frontend.components.ui import GREY, card

LETTERS = "ABCDE"


def label(text):  # small heading above each input
    return ft.Text(text, weight=ft.FontWeight.BOLD)


def sample_question(number, option_count):  # one question card with its answer options
    options = [ft.Container(ft.Row([ft.Text(LETTERS[i], weight=ft.FontWeight.BOLD, width=20),
                                    ft.Text(f"Answer option {LETTERS[i]}")]),
                            padding=10, border_radius=8, border=ft.Border.all(1, GREY))
               for i in range(option_count)]
    return card(ft.Column([ft.Text(f"{number}. Sample question: a real question from your PDF goes here.",
                                   weight=ft.FontWeight.BOLD), *options], spacing=8), padding=16)


def quiz_workspace(page):
    picker = ft.FilePicker()
    page.services.append(picker)  # the file chooser has to be registered with the page
    chosen = {"name": None}

    # ---------- left panel: settings ----------
    upload_icon = ft.Icon(ft.Icons.UPLOAD_FILE, size=40, color=ft.Colors.TEAL)
    upload_title = ft.Text("Click to choose a PDF", weight=ft.FontWeight.BOLD)
    upload_note = ft.Text("Your study notes, a chapter, slides...", color=GREY, size=12)

    async def choose_pdf():
        files = await picker.pick_files(file_type=ft.FilePickerFileType.CUSTOM,
                                        allowed_extensions=["pdf"])
        if not files:  # they closed the window without choosing
            return
        chosen["name"] = files[0].name
        upload_icon.icon, upload_icon.color = ft.Icons.PICTURE_AS_PDF, ft.Colors.GREEN
        upload_title.value = files[0].name
        upload_note.value = "Click to choose a different file"
        hint.value = ""
        page.update()

    upload_box = ft.Container(
        ft.Column([upload_icon, upload_title, upload_note], spacing=4,
                  horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        padding=28, border_radius=12, border=ft.Border.all(1, GREY),
        alignment=ft.Alignment.CENTER, ink=True, on_click=choose_pdf)

    question_count = ft.Dropdown(label="Number of questions", value="10", expand=True,
                                 options=[ft.DropdownOption(key=n, text=n) for n in ("5", "10", "15", "20")])
    option_count = ft.Dropdown(label="Options per question", value="4", expand=True,
                               options=[ft.DropdownOption(key=n, text=n) for n in ("2", "3", "4", "5")])
    instructions = ft.TextField(label="Instructions (optional)", multiline=True, min_lines=4, max_lines=6,
                                hint_text="For example: focus on chapter 2, keep the questions easy.")

    settings = card(ft.Column([
        label("1. Upload your PDF"), upload_box,
        label("2. Choose the options"), ft.Row([question_count, option_count], spacing=12),
        label("3. Tell the AI what you want"), instructions,
    ], spacing=14, scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH), padding=24, expand=5)

    # ---------- right panel: questions + button ----------
    empty = ft.Column([ft.Icon(ft.Icons.QUIZ, size=48, color=GREY),
                       ft.Text("Your questions will appear here.", color=GREY)],
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8)
    question_list = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
                              alignment=ft.MainAxisAlignment.CENTER,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[empty])
    count_text = ft.Text("", color=GREY)
    hint = ft.Text("", color=ft.Colors.ERROR)

    def generate():
        if not chosen["name"]:
            hint.value = "Choose a PDF first."
            page.update()
            return
        hint.value = ""
        total = int(question_count.value)
        question_list.alignment = ft.MainAxisAlignment.START
        question_list.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
        question_list.controls = [
            ft.Text("Preview only. The real questions will come from the server.", color=GREY, size=12),
            *[sample_question(n, int(option_count.value)) for n in range(1, total + 1)]]
        count_text.value = f"{total} questions"
        page.update()

    questions = card(ft.Column([
        ft.Row([ft.Text("Questions", size=20, weight=ft.FontWeight.BOLD), count_text],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        question_list,
        ft.Row([hint, ft.FilledButton("Generate quiz", icon=ft.Icons.AUTO_AWESOME, on_click=generate)],
               alignment=ft.MainAxisAlignment.END),
    ], spacing=12, expand=True), padding=24, expand=6)

    return ft.Row([settings, questions], spacing=16, expand=True,
                  vertical_alignment=ft.CrossAxisAlignment.STRETCH)
