from core import ft


class AuthStep(ft.Column):
    """Componente reutilizável de autenticação (usuário/senha) para os módulos de automação."""

    def __init__(
        self,
        system_name: str,
        on_continue,
        user_value: str = "",
        pass_value: str = "",
        user_label: str | None = None,
        pass_label: str | None = None,
    ):
        self.user_input = ft.TextField(
            label=user_label or f"Usuário {system_name}",
            value=user_value,
            prefix_icon=ft.Icons.PERSON_OUTLINE,
            border_radius=10,
            expand=True,
            filled=True,
        )
        self.pass_input = ft.TextField(
            label=pass_label or f"Senha {system_name}",
            password=True,
            can_reveal_password=True,
            expand=True,
            value=pass_value,
            prefix_icon=ft.Icons.LOCK_OUTLINE,
            border_radius=10,
            filled=True,
        )

        super().__init__(
            controls=[
                ft.Icon(ft.Icons.ACCOUNT_CIRCLE, size=70, color=ft.Colors.BLUE_700),
                ft.Text(
                    f"Autenticação {system_name}",
                    size=26,
                    weight=ft.FontWeight.BOLD,
                ),
                ft.Text(
                    "Verifique suas credenciais para acessar a automação.",
                    color=ft.Colors.GREY_500,
                ),
                self.user_input,
                self.pass_input,
                ft.Button(
                    content=ft.Row(
                        controls=[
                            ft.Text(
                                "Acessar e Continuar",
                                color=ft.Colors.WHITE,
                                size=16,
                                weight=ft.FontWeight.W_600,
                            ),
                            ft.Icon(ft.Icons.ARROW_FORWARD, color=ft.Colors.WHITE),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    style=ft.ButtonStyle(
                        bgcolor=ft.Colors.BLUE_700,
                        shape=ft.RoundedRectangleBorder(radius=10),
                        padding=ft.Padding.all(20),
                    ),
                    on_click=on_continue,
                ),
            ],
            visible=True,
            expand=True,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
