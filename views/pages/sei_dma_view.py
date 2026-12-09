from controllers.sei_dma_controller import SeiDmaController
from core import ft
from views.components.auth_step import AuthStep
from views.layouts.main_layout import MainLayout


class Sei_dmaView:
    def __init__(self, page, router):
        self.page = page
        self.router = router
        self.controller = SeiDmaController(page=self.page)
        self.system_name = "SEI"

    def render(self):
        credenciais_salvas = self.controller.load_saved_credentials(self.system_name)
        user_padrao = credenciais_salvas[0] if credenciais_salvas else ""
        pass_padrao = credenciais_salvas[1] if credenciais_salvas else ""

        self.login_step = AuthStep(
            system_name=self.system_name,
            on_continue=self.avancar_passo,
            user_value=user_padrao,
            pass_value=pass_padrao,
        )
        self.user_input = self.login_step.user_input
        self.pass_input = self.login_step.pass_input

        self.title_input = ft.TextField(
            label="Título do Processo",
            border_radius=10,
            filled=True,
            prefix_icon=ft.Icons.TITLE,
            expand=True,
        )

        self.text_input = ft.TextField(
            label="Texto do Processo",
            multiline=True,
            border_radius=10,
            filled=True,
            prefix_icon=ft.Icons.DESCRIPTION,
            min_lines=3,
            expand=True,
        )

        self.automacao_step = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Icon(
                            ft.Icons.ROCKET_LAUNCH, size=30, color=ft.Colors.ORANGE_500
                        ),
                        ft.Text(
                            "Dados da Automação", size=26, weight=ft.FontWeight.BOLD
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.START,
                ),
                self.title_input,
                self.text_input,
                ft.Row(
                    controls=[
                        ft.Button(
                            content=ft.Text(
                                "Voltar",
                                color=ft.Colors.BLUE_700,
                                weight=ft.FontWeight.BOLD,
                            ),
                            style=ft.ButtonStyle(
                                bgcolor=ft.Colors.TRANSPARENT,
                                padding=ft.Padding.all(20),
                            ),
                            expand=True,
                            on_click=self.voltar_passo,
                        ),
                        ft.Button(
                            content=ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.PLAY_ARROW, color=ft.Colors.WHITE),
                                    ft.Text(
                                        "Iniciar Automação",
                                        color=ft.Colors.WHITE,
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                ],
                            ),
                            style=ft.ButtonStyle(
                                bgcolor=ft.Colors.ORANGE_600,
                                padding=ft.Padding.all(20),
                                shape=ft.RoundedRectangleBorder(radius=10),
                            ),
                            on_click=lambda e: self.controller.start_automation(
                                self.title_input.value, self.text_input.value
                            ),
                            expand=True,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Divider(height=30, thickness=1, color=ft.Colors.GREY_300),
            ],
            visible=False,
            expand=False,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        )

        content = ft.Column(
            controls=[self.login_step, self.automacao_step],
            scroll=ft.ScrollMode.AUTO,
            spacing=20,
        )

        return MainLayout(page=self.page, content=content, router=self.router)

    def avancar_passo(self, e):
        sucesso = self.controller.save_credentials(
            self.user_input.value, self.pass_input.value, self.system_name
        )
        if sucesso:
            self.login_step.visible = False
            self.automacao_step.visible = True
            self.page.update()

    def voltar_passo(self, e):
        self.automacao_step.visible = False
        self.login_step.visible = True
        self.page.update()
