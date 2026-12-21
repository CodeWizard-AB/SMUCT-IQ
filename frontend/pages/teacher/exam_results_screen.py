"""Teacher participation, answer review, analytics, and result-management screen."""

import flet as ft

from frontend.components.ui import GREY, banner, card
from frontend.components.widgets import chip, screen, stats, table, title
from frontend.services import exam_results_service as results_service
from frontend.services import exam_service
from frontend.services.api import ApiError

ATTEMPT_COLORS = {
    "in_progress": ft.Colors.BLUE,
    "submitted": ft.Colors.GREEN,
    "timed_out": ft.Colors.ORANGE,
}


def minutes(seconds):
    return f"{seconds // 60}m {seconds % 60}s" if seconds else "—"


def percent(value):
    return "—" if value is None else f"{float(value):.1f}%"


def label(text):
    return text.replace("_", " ").capitalize() if text else "—"


def exam_results_screen(page, exam, back):
    """Render the complete teacher workspace for one exam."""
    message, say = banner(page)
    body = ft.Column([ft.ProgressRing()], spacing=16)
    adjust_area = ft.Column(spacing=0)
    detail_area = ft.Column(spacing=12)
    student_area = ft.Column(spacing=12)
    file_picker = ft.FilePicker()
    page.services.append(file_picker)
    data = {}
    attempt_filter = ft.Dropdown(
        label="Attempt status",
        value="all",
        width=210,
        options=[
            ft.DropdownOption(key="all", text="All statuses"),
            ft.DropdownOption(key="in_progress", text="In progress"),
            ft.DropdownOption(key="submitted", text="Submitted"),
            ft.DropdownOption(key="timed_out", text="Timed out"),
        ],
    )

    async def open_adjust(result):
        marks = ft.TextField(
            label=f"New marks (out of {result['total']})",
            value=str(result["obtained"]),
            width=220,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        reason = ft.TextField(label="Reason for the change", expand=True)
        save_button = ft.FilledButton("Save marks", icon=ft.Icons.SAVE)

        async def save():
            if not marks.value.strip().isdigit():
                say("error", "Marks must be a whole number.")
                return
            value = int(marks.value)
            if value < 0 or value > result["total"]:
                say("error", f"Marks must be between 0 and {result['total']}.")
                return
            if not reason.value.strip():
                say("error", "Write a reason. It is saved with the change.")
                return
            save_button.disabled = True
            page.update()
            try:
                await results_service.adjust_result(
                    result["id"],
                    value,
                    reason.value.strip(),
                )
            except ApiError as error:
                save_button.disabled = False
                say("error", str(error))
                return
            message.visible = False
            adjust_area.controls = []
            await load()

        def cancel():
            adjust_area.controls = []
            page.update()

        save_button.on_click = lambda e: page.run_task(save)
        adjust_area.controls = [
            card(
                ft.Column(
                    [
                        ft.Text(
                            f"Change marks for {result['student']} "
                            f"(attempt {result['number']})",
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.Row([marks, reason], spacing=12),
                        ft.Row(
                            [
                                ft.OutlinedButton("Cancel", on_click=lambda e: cancel()),
                                save_button,
                            ],
                            alignment=ft.MainAxisAlignment.END,
                            spacing=8,
                        ),
                    ],
                    spacing=12,
                ),
                padding=16,
            )
        ]
        page.update()

    async def show_attempt_detail(attempt):
        detail_area.controls = [ft.ProgressRing()]
        page.update()
        try:
            detail = await results_service.get_attempt_details(
                exam["id"],
                attempt["id"],
            )
        except ApiError as error:
            detail_area.controls = []
            say("error", str(error))
            return

        question_cards = []
        for question in detail["questions"]:
            awarded_marks = (
                question["awarded_marks"]
                if question["awarded_marks"] is not None
                else "—"
            )
            answer_rows = [
                ft.Text(f"Student answer: {question['student_answer'] or 'No answer'}"),
                ft.Text(f"Correct answer: {question['correct_answer'] or 'Not provided'}"),
                ft.Text(
                    f"Marks: {awarded_marks} / {question['marks']}"
                ),
            ]
            if question["topic"]:
                answer_rows.append(ft.Text(f"Topic: {question['topic']}", size=12, color=GREY))
            if question["feedback"]:
                answer_rows.append(ft.Text(f"Feedback: {question['feedback']}"))
            if question["explanation"]:
                answer_rows.append(ft.Text(f"Explanation: {question['explanation']}", color=GREY))
            for option in question["options"]:
                answer_rows.append(
                    ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.CHECK_CIRCLE
                                if option["is_correct"]
                                else ft.Icons.RADIO_BUTTON_UNCHECKED,
                                color=ft.Colors.GREEN if option["is_correct"] else GREY,
                                size=18,
                            ),
                            ft.Text(option["option_text"], expand=True),
                        ],
                        spacing=8,
                    )
                )
            question_cards.append(
                card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(
                                        f"Q{question['position']}. {question['text']}",
                                        weight=ft.FontWeight.BOLD,
                                        expand=True,
                                    ),
                                    chip(label(question["grading_status"])),
                                ]
                            ),
                            *answer_rows,
                        ],
                        spacing=8,
                    ),
                    padding=16,
                )
            )
        attempt_label = (
            f"Attempt {detail['number']}"
            if detail.get("number")
            else "Latest attempt"
        )
        detail_area.controls = [
            ft.Row(
                [
                    ft.Text(
                        f"{attempt_label} · {detail['student']} ({detail['email']})",
                        size=18,
                        weight=ft.FontWeight.BOLD,
                        expand=True,
                    ),
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        tooltip="Close attempt review",
                        on_click=lambda e: clear_detail(),
                    ),
                ]
            ),
            ft.Text(
                f"{label(detail['status'])} · Started {exam_service.local_time(detail['started'])}"
                f" · Submitted {exam_service.local_time(detail['submitted']) or 'Not submitted'}"
                f" · Time spent {minutes(detail['seconds'])}",
                color=GREY,
            ),
            *(question_cards or [ft.Text("This attempt has no question snapshots.", color=GREY)]),
        ]
        page.update()

    def clear_detail():
        detail_area.controls = []
        page.update()

    async def show_student_results(student_id):
        student_area.controls = [ft.ProgressRing()]
        page.update()
        try:
            record = await results_service.get_student_results(exam["id"], student_id)
        except ApiError as error:
            student_area.controls = []
            say("error", str(error))
            return
        rows = [
            [
                str(result["number"]),
                exam_service.local_time(result["submitted"]),
                f"{result['obtained']} / {result['total']}",
                percent(result["percentage"]),
                label(result["grading"]),
                label(result["publication"]),
            ]
            for result in record["results"]
        ]
        student_area.controls = [
            ft.Row(
                [
                    ft.Text(
                        f"All results for {record['student']} · {record['email']}",
                        size=18,
                        weight=ft.FontWeight.BOLD,
                        expand=True,
                    ),
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        tooltip="Close student results",
                        on_click=lambda e: clear_student_results(),
                    ),
                ]
            ),
            table(
                ["Attempt", "Submitted", "Marks", "Percent", "Grading", "Publication"],
                rows,
            )
            if rows
            else ft.Text("No results are available for this student.", color=GREY),
        ]
        page.update()

    def clear_student_results():
        student_area.controls = []
        page.update()

    async def export_results():
        try:
            csv_text = await results_service.export_results_csv(exam["id"])
        except ApiError as error:
            say("error", str(error))
            return
        try:
            saved_path = await file_picker.save_file(
                dialog_title="Export exam results",
                file_name="exam-results.csv",
                allowed_extensions=["csv"],
                file_type=ft.FilePickerFileType.CUSTOM,
                src_bytes=csv_text.encode("utf-8-sig"),
            )
        except ValueError as error:
            say("error", str(error))
            return
        if saved_path:
            say("success", f"Results exported to {saved_path}.")

    def render():
        summary, analytics = data["stats"], data["analytics"]
        result_rows = [
            [
                result["student"],
                str(result["number"]),
                exam_service.local_time(result["submitted"]),
                f"{result['obtained']} / {result['total']}",
                percent(result["percentage"]),
                chip(
                    "Passed" if result["passed"] else "Not passed",
                    ft.Colors.GREEN if result["passed"] else ft.Colors.RED,
                )
                if result["passed"] is not None
                else chip("Not graded", ft.Colors.GREY),
                label(result["grading"]),
                label(result["publication"]),
                ft.Row(
                    [
                        ft.TextButton(
                            "Student history",
                            on_click=lambda e, row=result: page.run_task(
                                show_student_results,
                                row["student_id"],
                            ),
                        ),
                        ft.OutlinedButton(
                            "Adjust marks",
                            disabled=result["grading"] != "complete",
                            tooltip=(
                                "Available after grading"
                                if result["grading"] != "complete"
                                else None
                            ),
                            on_click=lambda e, row=result: page.run_task(open_adjust, row),
                        ),
                    ],
                    spacing=4,
                    wrap=True,
                ),
            ]
            for result in data["results"]
        ]
        attempt_rows = [
            [
                attempt["student"],
                str(attempt["number"]),
                chip(
                    label(attempt["status"]),
                    ATTEMPT_COLORS.get(attempt["status"], ft.Colors.GREY),
                ),
                exam_service.local_time(attempt["started"]),
                exam_service.local_time(attempt["submitted"]),
                minutes(attempt["seconds"]),
                label(attempt["grading"]),
                ft.TextButton(
                    "Review",
                    on_click=lambda e, row=attempt: page.run_task(
                        show_attempt_detail,
                        row,
                    ),
                ),
            ]
            for attempt in data["attempts"]
        ]
        participant_rows = [
            [
                participant["student"],
                participant["email"],
                label(participant["enrollment"]),
                "Yes" if participant["has_attempted"] else "No",
                str(participant["attempt_count"]),
                label(participant["latest_status"]),
                exam_service.local_time(participant["latest_submitted"]),
                ft.TextButton(
                    "Review latest",
                    disabled=not participant["latest_attempt_id"],
                    on_click=lambda e, row=participant: page.run_task(
                        show_attempt_detail,
                        {
                            "id": row["latest_attempt_id"],
                            "student": row["student"],
                            "number": None,
                        },
                    ),
                ),
            ]
            for participant in data["participants"]
        ]
        question_rows = [
            [
                str(question["position"] or index),
                question["text"],
                str(question["graded"]),
                str(question["correct"]),
                percent(question["percent"]),
            ]
            for index, question in enumerate(analytics["questions"], 1)
        ]

        def section(heading, content, empty):
            return ft.Column(
                [
                    ft.Text(heading, size=18, weight=ft.FontWeight.BOLD),
                    content if content is not None else ft.Text(empty, color=GREY),
                ],
                spacing=8,
            )

        body.controls = [
            stats(
                ("Enrolled", str(summary["enrolled"]), ft.Icons.GROUPS),
                ("Attempted", str(summary["attempted"]), ft.Icons.EDIT_NOTE),
                ("Not attempted", str(summary["not_attempted"]), ft.Icons.PERSON_OFF),
                ("Participation", percent(summary["participation"]), ft.Icons.PIE_CHART),
            ),
            stats(
                ("Completed", str(summary["completed"]), ft.Icons.CHECK_CIRCLE),
                ("Completion", percent(summary["completion"]), ft.Icons.TASK_ALT),
                ("Class average", percent(analytics["average"]), ft.Icons.TRENDING_UP),
                ("Waiting for grading", str(analytics["pending"]), ft.Icons.HOURGLASS_EMPTY),
            ),
            section(
                "Enrolled participants",
                table(
                    [
                        "Student",
                        "Email",
                        "Enrollment",
                        "Attempted",
                        "Attempts",
                        "Latest status",
                        "Submitted",
                        "",
                    ],
                    participant_rows,
                )
                if participant_rows
                else None,
                "No students are enrolled in this course.",
            ),
            section(
                "Results",
                table(
                    [
                        "Student",
                        "Attempt",
                        "Submitted",
                        "Marks",
                        "Percent",
                        "Result",
                        "Grading",
                        "Published",
                        "Actions",
                    ],
                    result_rows,
                )
                if result_rows
                else None,
                "No results yet.",
            ),
            student_area,
            adjust_area,
            section(
                "Attempts",
                ft.Row([attempt_filter, ft.Container(expand=True)])
                if not attempt_rows
                else ft.Column(
                    [
                        ft.Row([attempt_filter, ft.Container(expand=True)]),
                        table(
                            [
                                "Student",
                                "Attempt",
                                "Status",
                                "Started",
                                "Submitted",
                                "Time spent",
                                "Grading",
                                "",
                            ],
                            attempt_rows,
                        ),
                    ],
                    spacing=8,
                ),
                "Nobody has started this exam yet.",
            ),
            detail_area,
            section(
                "Question performance",
                table(
                    ["#", "Question", "Graded", "Correct", "Score"],
                    question_rows,
                )
                if question_rows
                else None,
                "No question performance data yet.",
            ),
        ]
        page.update()

    async def load():
        try:
            data["stats"] = await results_service.get_statistics(exam["id"])
            data["analytics"] = await results_service.get_analytics(exam["id"])
            data["results"] = await results_service.list_results(exam["id"])
            selected_status = attempt_filter.value
            data["attempts"] = await results_service.list_attempts(
                exam["id"],
                status=None if selected_status == "all" else selected_status,
            )
            data["participants"] = await results_service.list_participants(exam["id"])
        except ApiError as error:
            body.controls = []
            say("error", str(error))
            return
        render()

    attempt_filter.on_select = lambda e: page.run_task(load)
    export_button = ft.OutlinedButton(
        "Export CSV",
        icon=ft.Icons.DOWNLOAD,
        on_click=lambda e: page.run_task(export_results),
    )
    page.run_task(load)
    return screen(
        ft.Row(
            [
                ft.TextButton("Back to exams", icon=ft.Icons.ARROW_BACK, on_click=lambda e: back()),
                ft.Container(expand=True),
                export_button,
                ft.IconButton(
                    ft.Icons.REFRESH,
                    tooltip="Refresh results",
                    on_click=lambda e: page.run_task(load),
                ),
            ]
        ),
        title(exam["title"], "Participation, answers, and results for this exam."),
        message,
        body,
    )
