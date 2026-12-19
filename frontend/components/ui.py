# ui.py: small pieces every page shares (colours, cards, message banner).

import flet as ft

TEAL = ft.Colors.TEAL
GREY = ft.Colors.ON_SURFACE_VARIANT

# banner looks: (background, icon, icon colour, text colour)
BANNERS = {
    "error": (ft.Colors.RED_100, ft.Icons.CANCEL, ft.Colors.RED_800, ft.Colors.RED_900),
    "success": (ft.Colors.GREEN_100, ft.Icons.CHECK_CIRCLE, ft.Colors.GREEN_800, ft.Colors.GREEN_900),
}


def card(content, padding=28, **options):  # a rounded box that holds some content
    return ft.Container(content=content, padding=padding, border_radius=16,
                        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW, **options)


def password_box(label):  # a password field with a show/hide eye
    return ft.TextField(label=label, prefix_icon=ft.Icons.LOCK,
                        password=True, can_reveal_password=True)


def brand():  # the big "SMUCT IQ" title used on the auth pages
    return ft.Column([ft.Text("SMUCT IQ", size=34, weight=ft.FontWeight.BOLD),
                      ft.Text("Quizzes from your own study material", color=GREY)],
                     spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER)


def banner(page):
    """A coloured message box. Returns (box, show).
    Put `box` on the page, then call show("error", "text") or show("success", "text")."""
    icon = ft.Icon(ft.Icons.CANCEL, size=22)
    text = ft.Text(expand=True)
    box = ft.Container(content=ft.Row([icon, text], spacing=10),
                       padding=12, border_radius=12, visible=False)

    def show(kind, message):
        background, icon_name, icon_color, text_color = BANNERS[kind]
        box.bgcolor = background
        icon.icon = icon_name
        icon.color = icon_color
        text.color = text_color
        text.value = message
        box.visible = True
        page.update()

    return box, show

# each role: (label, icon)
ROLES = {
    "student": ("Student", ft.Icons.SCHOOL),
    "teacher": ("Teacher", ft.Icons.CAST_FOR_EDUCATION),
}


def role_picker(selected="student"):
    """Student / Teacher buttons. Read the choice with picker.selected[0]."""
    return ft.SegmentedButton(
        selected=[selected], show_selected_icon=False,
        segments=[ft.Segment(value=key, label=ft.Text(label), icon=ft.Icon(icon))
                  for key, (label, icon) in ROLES.items()])


def role_chip(role):  # small coloured label like  [Teacher]
    label, color = {"teacher": ("Teacher", ft.Colors.ORANGE)}.get(role, ("Student", ft.Colors.BLUE))
    return ft.Container(ft.Text(label, size=12, color=color, weight=ft.FontWeight.BOLD),
                        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
                        border_radius=20, bgcolor=ft.Colors.with_opacity(0.15, color))