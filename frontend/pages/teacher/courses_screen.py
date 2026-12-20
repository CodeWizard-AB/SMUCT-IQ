# courses_screen.py: create and manage courses (look only).

import flet as ft

from frontend.components.ui import GREY, card
from frontend.components.widgets import screen, title

COURSES = [("Database Systems", "CSE 301", 58, 3), ("Programming 1", "CSE 101", 70, 2),
           ("Data Structures", "CSE 201", 0, 0)]


def course_row(name, code, students, exams):
    return card(ft.Row([ft.Icon(ft.Icons.SCHOOL, color=ft.Colors.TEAL),
                        ft.Column([ft.Text(name, weight=ft.FontWeight.BOLD),
                                   ft.Text(f"{code} · {students} students · {exams} exams", size=12, color=GREY)],
                                  spacing=0, expand=True),
                        ft.OutlinedButton("Manage")]), padding=16)


def courses_screen():
    return screen(
        title("Courses", "Create and manage your courses."),
        card(ft.Column([ft.Text("New course", weight=ft.FontWeight.BOLD),
                        ft.Row([ft.TextField(label="Course name", expand=True),
                                ft.TextField(label="Course code", width=160),
                                ft.FilledButton("Create course", icon=ft.Icons.ADD)], spacing=12)], spacing=12), padding=20),
        *[course_row(*course) for course in COURSES])
