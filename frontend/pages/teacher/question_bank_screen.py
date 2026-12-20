# question_bank_screen.py: save, organise, edit and reuse questions (look only).

import flet as ft

from frontend.components.question_card import question_card
from frontend.components.widgets import dropdown, screen, title

BANK = [
    {"text": "Which normal form removes partial dependencies?", "type": "MCQ",
     "options": ["First normal form", "Second normal form", "Third normal form", "BCNF"],
     "correct": "Second normal form", "explanation": "2NF removes partial dependency on part of a composite key.",
     "difficulty": "Medium", "topic": "Normalization", "marks": 2},
    {"text": "A table in 3NF can still contain transitive dependencies.", "type": "True/False",
     "options": ["True", "False"], "correct": "False",
     "explanation": "3NF exists to remove transitive dependencies.",
     "difficulty": "Easy", "topic": "Normalization", "marks": 1},
    {"text": "Explain the difference between INNER JOIN and LEFT JOIN.", "type": "Short answer",
     "options": [], "correct": "INNER JOIN keeps only matching rows; LEFT JOIN also keeps unmatched left rows.",
     "explanation": "Look for both the matching rule and the unmatched-rows rule.",
     "difficulty": "Hard", "topic": "SQL Joins", "marks": 5},
]


def question_bank_screen():
    return screen(
        title("Question bank", "Your saved questions. Edit them and reuse them in exams."),
        ft.Row([ft.TextField(label="Search questions", prefix_icon=ft.Icons.SEARCH, expand=True),
                dropdown("Type", ["All types", "MCQ", "True/False", "Short answer"], width=170),
                dropdown("Difficulty", ["Any", "Easy", "Medium", "Hard"], width=150),
                dropdown("Topic", ["All topics", "Normalization", "SQL Joins"], width=170)], spacing=12),
        *[question_card(q, number=i + 1) for i, q in enumerate(BANK)])
