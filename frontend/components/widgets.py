# widgets.py: small building blocks the teacher screens are made from.

import flet as ft

from frontend.components.ui import GREY, TEAL, card

STATUS_COLORS = {"Draft": ft.Colors.GREY, "Scheduled": ft.Colors.BLUE, "Published": ft.Colors.GREEN,
                 "Closed": ft.Colors.ORANGE, "Archived": ft.Colors.BROWN}
DIFFICULTY_COLORS = {"Easy": ft.Colors.GREEN, "Medium": ft.Colors.ORANGE, "Hard": ft.Colors.RED}


def screen(*controls):  # a whole screen: a scrolling column of controls
    return ft.Column(list(controls), spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)


def title(text, subtitle):
    return ft.Column([ft.Text(text, size=28, weight=ft.FontWeight.BOLD),
                      ft.Text(subtitle, size=14, color=GREY)], spacing=2)


def chip(text, color=TEAL):  # small coloured label like  [Published]
    return ft.Container(ft.Text(text, size=12, color=color, weight=ft.FontWeight.BOLD),
                        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
                        border_radius=20, bgcolor=ft.Colors.with_opacity(0.15, color))


def stats(*items):  # a row of number tiles: stats(("Exams", "6", icon), ...)
    def tile(label, value, icon):
        badge = ft.Container(ft.Icon(icon, color=TEAL, size=26), padding=12, border_radius=14,
                             bgcolor=ft.Colors.with_opacity(0.12, TEAL))
        return card(ft.Row([badge,
                            ft.Column([ft.Text(value, size=26, weight=ft.FontWeight.BOLD),
                                       ft.Text(label, color=GREY)], spacing=0)], spacing=14),
                    padding=18, expand=True)

    return ft.Row([tile(label, value, icon) for label, value, icon in items], spacing=16)


def table(headers, rows):  # a simple table. A cell can be text or any control.
    return card(ft.Column([ft.DataTable(
        heading_row_color=ft.Colors.with_opacity(0.08, TEAL),
        divider_thickness=0.5,
        columns=[ft.DataColumn(ft.Text(h, weight=ft.FontWeight.BOLD)) for h in headers],
        rows=[ft.DataRow([ft.DataCell(c if isinstance(c, ft.Control) else ft.Text(c)) for c in row])
              for row in rows])], scroll=ft.ScrollMode.AUTO), padding=12)


def dropdown(label, choices, value=None, **options):  # a dropdown from a plain list of words
    return ft.Dropdown(label=label, value=value or choices[0], expand=True, border_radius=12,
                       options=[ft.DropdownOption(key=c, text=c) for c in choices], **options)