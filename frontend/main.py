import flet as ft


def main(page: ft.Page):
    page.title = "SMUCT IQ"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.window.width = 1100
    page.window.height = 750
    page.padding = 30

    welcome = ft.Column(
        controls=[
            ft.Text(
                "SMUCT IQ",
                size=42,
                weight=ft.FontWeight.BOLD,
            ),
            ft.Text(
                "AI-Powered University Examination Platform",
                size=18,
            ),
            ft.Container(height=20),
            ft.Text(
                "Welcome to the university examinations with the help of AI.",
                size=16,
            ),
            ft.Text(
                "Your academic assessment platform is coming soon.",
                size=14,
                color=ft.Colors.GREY,
            ),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        expand=True,
    )

    page.add(welcome)


if __name__ == "__main__":
    ft.run(main)
