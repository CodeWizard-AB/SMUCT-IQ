# question_card.py: shows ONE question with everything the AI sends back:
# text, options, correct answer, explanation, difficulty, topic, marks, type, and its review status.

import flet as ft

from frontend.components.ui import GREY, card
from frontend.components.widgets import DIFFICULTY_COLORS, chip

LETTERS = "ABCDE"

# review status -> chip colour (a status we do not know yet just gets teal)
QUESTION_STATUS_COLORS = {"draft": ft.Colors.ORANGE, "approved": ft.Colors.GREEN, "active": ft.Colors.GREEN,
                          "archived": ft.Colors.GREY}


def question_card(q, number=None, actions=True):
    """q is a dict: text, type, options, correct, explanation, difficulty, topic, marks (and optionally status).

    actions:  False       no buttons
              a list      those buttons, shown at the bottom right (the question bank uses this)
              True        the old look-only Edit / Delete buttons"""
    heading = f"{number}. {q['text']}" if number else q["text"]
    chips = [chip(q["type"], ft.Colors.BLUE), chip(q["difficulty"], DIFFICULTY_COLORS[q["difficulty"]]),
             chip(q["topic"], ft.Colors.PURPLE),
             chip(f"{q['marks']} mark" + ("" if q["marks"] == 1 else "s"), ft.Colors.TEAL)]
    if q.get("status"):
        chips.insert(0, chip(q["status"].capitalize(), QUESTION_STATUS_COLORS.get(q["status"], ft.Colors.TEAL)))
    rows = [ft.Row(chips, spacing=6, wrap=True),
            ft.Text(heading, weight=ft.FontWeight.BOLD)]

    if q["options"]:  # MCQ and true/false: list the options, the correct one in green
        for i, option in enumerate(q["options"]):
            right = option == q["correct"]
            rows.append(ft.Container(
                ft.Row([ft.Text(LETTERS[i], weight=ft.FontWeight.BOLD, width=20), ft.Text(option, expand=True),
                        ft.Icon(ft.Icons.CHECK_CIRCLE, color=ft.Colors.GREEN, size=20, visible=right)]),
                padding=10, border_radius=8,
                border=ft.Border.all(2 if right else 1, ft.Colors.GREEN if right else GREY)))
    else:  # short answer: show the model answer
        rows.append(ft.Container(ft.Text(f"Correct answer: {q['correct']}"), padding=10, border_radius=8,
                                 border=ft.Border.all(2, ft.Colors.GREEN)))

    rows.append(ft.Container(ft.Text(f"Explanation: {q['explanation']}", size=12, color=GREY),
                             padding=10, border_radius=8, bgcolor=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE)))
    if isinstance(actions, (list, tuple)):
        if actions:
            rows.append(ft.Row(list(actions), alignment=ft.MainAxisAlignment.END, spacing=8, wrap=True))
    elif actions:
        rows.append(ft.Row([ft.TextButton("Edit", icon=ft.Icons.EDIT),
                            ft.TextButton("Delete", icon=ft.Icons.DELETE)], alignment=ft.MainAxisAlignment.END))
    return card(ft.Column(rows, spacing=8), padding=16)


def sample_question(number, qtype, difficulty, topic, marks, option_count):
    """A made-up question in the same shape the AI will send. Used until the server is connected."""
    if qtype == "MCQ":
        options = [f"Answer option {LETTERS[i]}" for i in range(option_count)]
        correct = options[number % option_count]
        text = f"Sample question {number} about {topic}."
    elif qtype == "True/False":
        options, correct = ["True", "False"], "True" if number % 2 else "False"
        text = f"Sample statement {number} about {topic}. Is it true or false?"
    else:
        options, correct = [], "A short model answer goes here."
        text = f"Sample question {number} about {topic}: explain in one or two sentences."
    return {"text": text, "type": qtype, "options": options, "correct": correct,
            "explanation": "The reason the correct answer is right will be written here.",
            "difficulty": difficulty, "topic": topic, "marks": marks}