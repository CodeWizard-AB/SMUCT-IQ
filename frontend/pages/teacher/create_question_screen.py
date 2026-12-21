# create_question_screen.py: write a question yourself, without AI. Saved with POST /api/v1/questions.

import flet as ft

from frontend.components.ui import banner, card
from frontend.components.widgets import dropdown, screen, title
from frontend.services import question_service
from frontend.services.api import ApiError

LETTERS = "ABCD"


def create_question_screen(page):
    message, say = banner(page)

    qtype = dropdown("Question type", ["MCQ", "True/False", "Short answer"])
    difficulty = dropdown("Difficulty", ["Easy", "Medium", "Hard"], "Medium")
    level = dropdown("Educational level", ["School", "College", "University", "Professional"], "University")
    language = dropdown("Language", ["English", "Bangla"])
    text = ft.TextField(label="Question text", multiline=True, min_lines=3, max_lines=5)
    options = [ft.TextField(label=f"Option {letter}") for letter in LETTERS]
    correct_letter = dropdown("Correct answer", list(LETTERS))
    correct_tf = dropdown("Correct answer", ["True", "False"])
    model_answer = ft.TextField(label="Model answer", multiline=True, min_lines=2, max_lines=4)
    explanation = ft.TextField(label="Explanation", multiline=True, min_lines=2, max_lines=4)
    topic = ft.TextField(label="Topic", expand=True)
    marks = ft.TextField(label="Marks", value="1", width=140, keyboard_type=ft.KeyboardType.NUMBER)
    save_button = ft.FilledButton("Save to question bank", icon=ft.Icons.SAVE)

    mcq_part = ft.Column([*options, correct_letter], spacing=14)
    tf_part = ft.Column([correct_tf], spacing=14, visible=False)
    short_part = ft.Column([model_answer], spacing=14, visible=False)

    def type_changed():  # show only the fields that fit the chosen type
        mcq_part.visible = qtype.value == "MCQ"
        tf_part.visible = qtype.value == "True/False"
        short_part.visible = qtype.value == "Short answer"
        page.update()

    qtype.on_select = type_changed

    def build():
        """Turn the form into (options, correct_answer), or raise ValueError with a message for the teacher."""
        if qtype.value == "MCQ":
            filled = [(letter, box.value.strip()) for letter, box in zip(LETTERS, options) if box.value.strip()]
            if len(filled) < 2:
                raise ValueError("Fill in at least two options.")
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
        if qtype.value == "True/False":
            return [{"option_text": v, "is_correct": v == correct_tf.value} for v in ("True", "False")], correct_tf.value
        if not model_answer.value.strip():
            raise ValueError("Write the model answer.")
        return [], model_answer.value.strip()

    async def save():
        if not text.value.strip():
            say("error", "Write the question text first.")
            return
        try:
            built_options, answer = build()
        except ValueError as error:
            say("error", str(error))
            return
        if not marks.value.strip().isdigit() or not 1 <= int(marks.value) <= 100:
            say("error", "Marks must be a whole number between 1 and 100.")
            return
        save_button.disabled = True
        page.update()
        problem, saved = None, None
        try:
            saved = await question_service.create_question(
                text.value.strip(), qtype.value, difficulty.value, explanation.value.strip(),
                topic.value.strip() or "General", int(marks.value),
                level.value, language.value, built_options, answer)
        except ApiError as error:
            problem = str(error)
        save_button.disabled = False
        if problem:
            say("error", problem)
            return
        text.value = explanation.value = model_answer.value = ""
        for box in options:
            box.value = ""
        say("success", f"Saved to your question bank (status: {saved.get('status', 'saved')}).")

    save_button.on_click = save
    return screen(
        title("Create a question", "Write a question yourself and save it to your question bank."),
        message,
        card(ft.Column([
            ft.Row([qtype, difficulty], spacing=12),
            ft.Row([level, language], spacing=12),
            text, mcq_part, tf_part, short_part, explanation,
            ft.Row([topic, marks], spacing=12),
            ft.Row([save_button], alignment=ft.MainAxisAlignment.END),
        ], spacing=14), padding=24))