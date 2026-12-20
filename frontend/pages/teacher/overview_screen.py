# overview_screen.py: the teacher's home: exams, students and performance at a glance.

import flet as ft

from frontend.components.widgets import STATUS_COLORS, chip, screen, stats, table, title


def overview_screen():
    return screen(
        title("Teacher dashboard", "Your exams, students and results at a glance."),
        stats(("Exams", "6", ft.Icons.ASSIGNMENT), ("Students", "128", ft.Icons.GROUP),
              ("Average score", "74%", ft.Icons.TRENDING_UP), ("Questions saved", "142", ft.Icons.LIBRARY_BOOKS)),
        ft.Text("Recent exams", size=18, weight=ft.FontWeight.BOLD),
        table(["Exam", "Course", "Status", "Attempts", "Average"],
              [["Normalization Quiz", "Database Systems", chip("Published", STATUS_COLORS["Published"]), "58", "78%"],
               ["SQL Joins Test", "Database Systems", chip("Scheduled", STATUS_COLORS["Scheduled"]), "0", "-"],
               ["Python Basics", "Programming 1", chip("Closed", STATUS_COLORS["Closed"]), "70", "71%"]]))
