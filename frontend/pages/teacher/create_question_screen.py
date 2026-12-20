# create_question_screen.py: write a question yourself, without AI (look only).

import flet as ft

from frontend.components.ui import card
from frontend.components.widgets import dropdown, screen, title


def create_question_screen():
    options = [ft.TextField(label=f"Option {letter}") for letter in "ABCD"]
    return screen(
        title("Create a question", "Write a question yourself and save it to your question bank."),
        card(ft.Column([
            ft.Row([dropdown("Question type", ["MCQ", "True/False", "Short answer"]),
                    dropdown("Difficulty", ["Easy", "Medium", "Hard"], "Medium")], spacing=12),
            ft.TextField(label="Question text", multiline=True, min_lines=3, max_lines=5),
            *options,
            dropdown("Correct answer", ["A", "B", "C", "D"]),
            ft.TextField(label="Explanation", multiline=True, min_lines=2, max_lines=4),
            ft.Row([ft.TextField(label="Topic", expand=True),
                    ft.TextField(label="Marks", value="1", width=140, keyboard_type=ft.KeyboardType.NUMBER)],
                   spacing=12),
            ft.Row([ft.FilledButton("Save to question bank", icon=ft.Icons.SAVE)], alignment=ft.MainAxisAlignment.END),
        ], spacing=14), padding=24))
