from controllers.sigaf_contrapartida_controller import SigafContrapartidaController
from core import ft
from views.components.auth_step import AuthStep
from views.layouts.main_layout import MainLayout


class Sigaf_contrapartidaView:
    def __init__(self, page, router):
        self.page = page
        self.router = router
        self.controller = SigafContrapartidaController(page=self.page)
        self.system_name = "SIGAF"
        self.file = ft.FilePicker()

    async def pick_file_handler(self, e):
        files = await self.file.pick_files(
            allow_multiple=False, allowed_extensions=["xls", "xlsx"]
        )
        if files:
            self.caminho_arquivo_input.value = files[0].path
            self.caminho_arquivo_input.update()

    def render(self):
        if self.file not in self.page.services:
            self.page.services.append(self.file)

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

        self.number_cib_input = ft.TextField(
            label="Número da CIB/BA",
            hint_text="Ex: 485/2025",
            expand=True,
            border_radius=10,
            filled=True,
            prefix_icon=ft.Icons.NUMBERS,
        )

        self.caminho_arquivo_input = ft.TextField(
            label="Caminho do Arquivo",
            border_radius=10,
            cursor_color=ft.Colors.ORANGE_500,
            expand=True,
        )
        self.button_pick_file = ft.IconButton(
            icon=ft.Icons.UPLOAD_FILE,
            icon_color=ft.Colors.GREEN_500,
            tooltip="Escolher Arquivo",
            on_click=self.pick_file_handler,
        )
        self.arquivo_input = ft.Row(
            [self.caminho_arquivo_input, self.button_pick_file],
            alignment=ft.MainAxisAlignment.START,
            expand=True,
            spacing=10,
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
                ft.Text(
                    "Clique no botão verde para selecionar o arquivo.",
                    color=ft.Colors.GREY_500,
                ),
                self.number_cib_input,
                self.arquivo_input,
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
                            on_click=lambda _: self.controller.start_automation(
                                self.number_cib_input.value,
                                self.caminho_arquivo_input.value,
                                self.system_name,
                            ),
                            expand=True,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
            ],
            visible=False,
            expand=True,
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
