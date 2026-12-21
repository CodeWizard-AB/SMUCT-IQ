"""Student exam discovery, details, and pre-exam instructions."""

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, screen, title
from frontend.services import exam_service, student_service
from frontend.services.api import ApiError

AVAILABILITY_COLORS = {
    "upcoming": ft.Colors.BLUE,
    "active": ft.Colors.GREEN,
    "completed": ft.Colors.GREY,
}


def exam_card(exam, on_open, on_view_attempt=None):
    """Render one available exam or one completed attempt."""
    completed = bool(exam.get("attempt_id") and on_view_attempt)
    info = [
        exam.get("course", ""),
        exam.get("teacher", ""),
        f"{exam.get('minutes', 0)} min",
        f"{exam.get('marks', 0)} marks",
    ]
    if not completed and exam.get("attempts_left") is not None:
        remaining = exam["attempts_left"]
        info.append(f"{remaining} attempt{'s' if remaining != 1 else ''} left")
    when = []
    if exam.get("starts_at"):
        when.append(f"Opens {exam_service.local_time(exam['starts_at'])}")
    if exam.get("ends_at"):
        when.append(f"Closes {exam_service.local_time(exam['ends_at'])}")
    if completed and exam.get("submitted_at"):
        when.append(f"Submitted {exam_service.local_time(exam['submitted_at'])}")

    availability = "completed" if completed else exam.get("availability")
    badges = []
    if availability:
        badges.append(
            chip(
                availability.replace("_", " ").capitalize(),
                AVAILABILITY_COLORS.get(availability, ft.Colors.TEAL),
            )
        )
    if exam.get("in_progress_id"):
        badges.append(chip("In progress", ft.Colors.BLUE))
    if completed and exam.get("attempt_number"):
        badges.append(chip(f"Attempt {exam['attempt_number']}", ft.Colors.GREY))

    action = (
        ft.OutlinedButton(
            "View result",
            icon=ft.Icons.ASSESSMENT,
            on_click=lambda e: on_view_attempt(exam["attempt_id"], exam["title"]),
        )
        if completed
        else ft.FilledButton(
            "View details",
            icon=ft.Icons.ARROW_FORWARD,
            on_click=lambda e: on_open(exam),
        )
    )
    details = [
        ft.Row(
            [ft.Text(exam["title"], size=17, weight=ft.FontWeight.BOLD), *badges],
            spacing=8,
            wrap=True,
        ),
        ft.Text(" · ".join(part for part in info if part), size=12, color=GREY),
    ]
    if exam.get("description"):
        details.append(ft.Text(exam["description"], size=13, color=GREY, max_lines=2))
    if when:
        details.append(ft.Text(" · ".join(when), size=12, color=GREY))
    return card(
        ft.Row(
            [
                ft.Container(
                    ft.Icon(ft.Icons.ASSIGNMENT, color=ft.Colors.TEAL, size=24),
                    padding=12,
                    border_radius=12,
                    bgcolor=ft.Colors.TEAL_100,
                ),
                ft.Column(details, spacing=5, expand=True),
                action,
            ],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=18,
    )


def exams_screen(page, on_open_exam, on_view_attempt):
    message, say = banner(page)
    mode = {"value": "available"}
    search = ft.TextField(
        label="Search exams, courses, or teachers",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        on_submit=lambda e: page.run_task(load),
    )
    status = ft.Text("Loading exams...", color=GREY)
    exam_list = ft.Column(spacing=12)

    async def load():
        status.value = "Loading exams..."
        page.update()
        try:
            if mode["value"] == "upcoming":
                exams = await student_service.list_upcoming(search.value or "")
            elif mode["value"] == "completed":
                exams = await student_service.list_completed(search.value or "")
            elif mode["value"] == "active":
                exams = await student_service.list_exams(
                    search.value or "",
                    availability="active",
                )
            else:
                exams = await student_service.list_exams(search.value or "")
        except ApiError as error:
            status.value = ""
            exam_list.controls = []
            say("error", str(error))
            return
        exam_list.controls = [
            exam_card(exam, on_open_exam, on_view_attempt)
            for exam in exams
        ]
        if exams:
            status.value = f"{len(exams)} exam{'s' if len(exams) != 1 else ''}"
        elif mode["value"] == "completed":
            status.value = "No completed exams yet. Your attempts will appear here."
        else:
            status.value = "No matching exams. Try a different search or check back later."
        page.update()

    def select_mode(value):
        mode["value"] = value
        for key, button in mode_buttons.items():
            button.bgcolor = ft.Colors.TEAL_100 if key == value else None
            button.content.color = ft.Colors.TEAL if key == value else GREY
            button.content.weight = ft.FontWeight.BOLD if key == value else ft.FontWeight.NORMAL
        page.run_task(load)
        page.update()

    mode_buttons = {
        key: ft.Container(
            ft.Text(label, color=GREY),
            padding=ft.Padding.symmetric(horizontal=14, vertical=9),
            border_radius=10,
            ink=True,
            on_click=lambda e, key=key: select_mode(key),
        )
        for key, label in (
            ("available", "All exams"),
            ("active", "Available now"),
            ("upcoming", "Upcoming"),
            ("completed", "Completed"),
        )
    }
    search_button = ft.IconButton(
        icon=ft.Icons.SEARCH,
        tooltip="Search",
        on_click=lambda e: page.run_task(load),
    )
    page.run_task(load)
    return screen(
        title("Exams", "Find an exam, review its details, and begin when you are ready."),
        message,
        ft.Row([search, search_button], spacing=8),
        ft.Row(list(mode_buttons.values()), spacing=6),
        status,
        exam_list,
    )


def info_tile(label, value, icon):
    return card(
        ft.Row(
            [
                ft.Icon(icon, color=ft.Colors.TEAL),
                ft.Column(
                    [
                        ft.Text(value, size=20, weight=ft.FontWeight.BOLD),
                        ft.Text(label, color=GREY, size=12),
                    ],
                    spacing=0,
                ),
            ],
            spacing=12,
        ),
        padding=16,
        expand=True,
    )


def instructions_screen(page, exam, on_start, on_back):
    message, _ = banner(page)
    start_allowed = (
        exam["availability"] == "active"
        and (
            exam["attempts_left"] is None
            or exam["attempts_left"] > 0
            or bool(exam["in_progress_id"])
        )
    )
    start_label = (
        "Start exam"
        if start_allowed
        else "Opens later"
        if exam["availability"] == "upcoming"
        else "No attempts remaining"
    )
    start_button = ft.FilledButton(
        start_label,
        icon=ft.Icons.PLAY_ARROW,
        disabled=True,
        on_click=lambda e: on_start(exam),
    )

    def agreed(e):
        start_button.disabled = not e.control.value or not start_allowed
        page.update()

    rules = [
        "The timer starts when you begin and cannot be paused.",
        "Your answers are saved as you work.",
        "You can move between questions at any time.",
        "The server submits your attempt when time expires.",
        "Keep the app open until your attempt is submitted.",
    ]
    tiles = [
        info_tile("Duration", f"{exam['minutes']} min", ft.Icons.TIMER),
        info_tile("Total marks", str(exam["marks"]), ft.Icons.GRADE),
    ]
    if exam["attempts_left"] is not None:
        tiles.append(info_tile("Attempts remaining", str(exam["attempts_left"]), ft.Icons.REPLAY))
    subtitle = " · ".join(part for part in (exam["course"], exam["teacher"]) if part)
    return screen(
        title(exam["title"], subtitle),
        message,
        ft.Row(tiles, spacing=12),
        card(
            ft.Column(
                [
                    ft.Text("About this exam", weight=ft.FontWeight.BOLD),
                    ft.Text(exam["description"]) if exam["description"] else ft.Container(),
                    ft.Text(
                        exam["instructions"] or "Your teacher added no special instructions.",
                    ),
                    ft.Text(
                        "This exam is not open yet."
                        if exam["availability"] == "upcoming"
                        else "You have no attempts remaining."
                        if not start_allowed
                        else "",
                        color=GREY,
                        visible=not start_allowed,
                    ),
                    ft.Divider(),
                    ft.Text("Before you begin", weight=ft.FontWeight.BOLD),
                    *[
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.CHECK, size=18, color=ft.Colors.TEAL),
                                ft.Text(rule, expand=True),
                            ],
                            spacing=8,
                        )
                        for rule in rules
                    ],
                    ft.Divider(),
                    ft.Checkbox(label="I have read the instructions", on_change=agreed),
                    ft.Row(
                        [
                            ft.OutlinedButton(
                                "Back to exams",
                                icon=ft.Icons.ARROW_BACK,
                                on_click=lambda e: on_back(),
                            ),
                            start_button,
                        ],
                        alignment=ft.MainAxisAlignment.END,
                    ),
                ],
                spacing=12,
            ),
            padding=24,
        ),
    )
