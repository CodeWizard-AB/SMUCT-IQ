# widgets.py: small building blocks the teacher screens are made from.

import flet as ft

from frontend.components.ui import GREY, card

STATUS_COLORS = {"Draft": ft.Colors.GREY, "Scheduled": ft.Colors.BLUE, "Published": ft.Colors.GREEN,
                 "Closed": ft.Colors.ORANGE, "Archived": ft.Colors.BROWN}
DIFFICULTY_COLORS = {"Easy": ft.Colors.GREEN, "Medium": ft.Colors.ORANGE, "Hard": ft.Colors.RED}


def screen(*controls):  # a whole screen: a scrolling column of controls
    return ft.Column(list(controls), spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)


def title(text, subtitle):
    return ft.Column([ft.Text(text, size=26, weight=ft.FontWeight.BOLD),
                      ft.Text(subtitle, color=GREY)], spacing=2)


def chip(text, color=ft.Colors.TEAL):  # small coloured label like  [Published]
    return ft.Container(ft.Text(text, size=12, color=color, weight=ft.FontWeight.BOLD),
                        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
                        border_radius=20, bgcolor=ft.Colors.with_opacity(0.15, color))


def stats(*items):  # a row of number tiles: stats(("Exams", "6", icon), ...)
    return ft.Row([card(ft.Row([ft.Icon(icon, color=ft.Colors.TEAL, size=30),
                                ft.Column([ft.Text(value, size=24, weight=ft.FontWeight.BOLD),
                                           ft.Text(label, color=GREY)], spacing=0)], spacing=14),
                        padding=18, expand=True) for label, value, icon in items], spacing=12)


def table(headers, rows):  # a simple table. A cell can be text or any control.
    return card(ft.Column([ft.DataTable(
        columns=[ft.DataColumn(ft.Text(h, weight=ft.FontWeight.BOLD)) for h in headers],
        rows=[ft.DataRow([ft.DataCell(c if isinstance(c, ft.Control) else ft.Text(c)) for c in row])
              for row in rows])], scroll=ft.ScrollMode.AUTO), padding=12)


def dropdown(label, choices, value=None, **options):  # a dropdown from a plain list of words
    return ft.Dropdown(label=label, value=value or choices[0], expand=True,
                       options=[ft.DropdownOption(key=c, text=c) for c in choices], **options)
