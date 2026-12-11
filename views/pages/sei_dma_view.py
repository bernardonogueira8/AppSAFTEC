from controllers.sei_dma_controller import SeiDmaController
from core import asyncio, ft
from core.logger import get_logger
from views.layouts.main_layout import MainLayout

logger = get_logger("SeiDmaView")


class Sei_dmaView:
    def __init__(self, page, router):
        self.page = page
        self.router = router
        self.controller = SeiDmaController(page=self.page)
        self.system_name = "SEI"
        self.redmine_system_name = "Redmine"

        self.controller.on_status = self._on_status
        self.controller.on_done = self._on_done
        self.controller.on_error = self._on_error

        self._loop = None
        self._last_sei_number = ""
        self.clipboard = ft.Clipboard()

    async def _async_refresh(self):
        try:
            self.page.update()
        except Exception:
            pass

    def _refresh(self):
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self._async_refresh(), self._loop)
        else:
            try:
                self.page.update()
            except Exception:
                pass

    def _on_status(self, msg: str):
        self._status_text.value = msg
        self._status_text.color = ft.Colors.SECONDARY
        self._refresh()

    def _on_done(
        self,
        numero_sei: str,
        issue_id: str | None,
        issue_url: str | None,
        resumo: str,
    ):
        self._last_sei_number = numero_sei or ""
        self._status_text.value = resumo
        self._status_text.color = ft.Colors.GREEN_700
        self._progress.visible = False
        self._btn_start.disabled = False

        detalhes = []
        if numero_sei:
            detalhes.append(f"Processo SEI: {numero_sei}")
        if issue_id:
            detalhes.append(f"Tarefa Redmine: #{issue_id}")
        if issue_url:
            detalhes.append(f"URL: {issue_url}")

        self._result_text.value = "\n".join(detalhes)
        self._result_card.visible = bool(detalhes)
        self._btn_copy_sei.visible = bool(numero_sei)
        self._refresh()

    def _on_error(self, msg: str):
        self._status_text.value = f"Erro: {msg}"
        self._status_text.color = ft.Colors.ERROR
        self._progress.visible = False
        self._btn_start.disabled = False
        self._refresh()

    async def _copy_sei_number(self, e):
        if not self._last_sei_number:
            return
        try:
            await self.clipboard.set(self._last_sei_number)
            self.controller._show_snack(
                f"Número SEI {self._last_sei_number} copiado!"
            )
        except Exception as ex:
            logger.error(f"Erro ao copiar número SEI: {ex}")

    def _on_toggle_redmine(self, e):
        ativo = bool(self.redmine_switch.value)
        self.redmine_login_box.visible = ativo
        self.redmine_options_row.visible = ativo
        self.page.update()

    def render(self):
        if self.clipboard not in self.page.services:
            self.page.services.append(self.clipboard)

        cred_sei = self.controller.load_saved_credentials(self.system_name)
        sei_user = cred_sei[0] if cred_sei else ""
        sei_pass = cred_sei[1] if cred_sei else ""

        cred_redmine = self.controller.load_saved_credentials(self.redmine_system_name)
        redmine_user = cred_redmine[0] if cred_redmine else ""
        redmine_pass = cred_redmine[1] if cred_redmine else ""

        # --- PASSO 1: LOGIN DIVIDIDO VERTICALMENTE (SEI | REDMINE) ---
        self.user_input = ft.TextField(
            label="Usuário SEI",
            value=sei_user,
            prefix_icon=ft.Icons.PERSON_OUTLINE,
            border_radius=10,
            filled=True,
        )
        self.pass_input = ft.TextField(
            label="Senha SEI",
            password=True,
            can_reveal_password=True,
            value=sei_pass,
            prefix_icon=ft.Icons.LOCK_OUTLINE,
            border_radius=10,
            filled=True,
        )

        sei_login_pane = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Icon(
                        ft.Icons.ACCOUNT_CIRCLE, size=64, color=ft.Colors.BLUE_700
                    ),
                    ft.Text(
                        "Autenticação SEI",
                        size=24,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        "Credenciais de acesso ao SEI Bahia.",
                        color=ft.Colors.GREY_500,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    self.user_input,
                    self.pass_input,
                ],
                spacing=14,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            expand=True,
            alignment=ft.Alignment.CENTER,
            padding=ft.Padding.symmetric(horizontal=28, vertical=16),
        )

        self.redmine_switch = ft.Switch(
            label="Abrir tarefa no Redmine após o SEI",
            value=True,
            on_change=self._on_toggle_redmine,
        )

        self.redmine_user_input = ft.TextField(
            label="Login Redmine",
            value=redmine_user,
            prefix_icon=ft.Icons.ACCOUNT_BOX_OUTLINED,
            border_radius=10,
            filled=True,
        )
        self.redmine_pass_input = ft.TextField(
            label="Senha Redmine",
            password=True,
            can_reveal_password=True,
            value=redmine_pass,
            prefix_icon=ft.Icons.LOCK_OUTLINE,
            border_radius=10,
            filled=True,
        )

        self.redmine_login_box = ft.Column(
            controls=[
                self.redmine_user_input,
                self.redmine_pass_input,
            ],
            spacing=14,
            visible=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

        redmine_login_pane = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Icon(
                        ft.Icons.BUG_REPORT_ROUNDED,
                        size=64,
                        color=ft.Colors.RED_700,
                    ),
                    ft.Text(
                        "Autenticação Redmine",
                        size=24,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        "redmine.saude.ba.gov.br",
                        color=ft.Colors.GREY_500,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    self.redmine_switch,
                    self.redmine_login_box,
                ],
                spacing=14,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            expand=True,
            alignment=ft.Alignment.CENTER,
            padding=ft.Padding.symmetric(horizontal=28, vertical=16),
        )

        self.login_step = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        sei_login_pane,
                        ft.VerticalDivider(width=1),
                        redmine_login_pane,
                    ],
                    expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
                ft.Container(
                    content=ft.Button(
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
                            tight=True,
                        ),
                        style=ft.ButtonStyle(
                            bgcolor=ft.Colors.BLUE_700,
                            shape=ft.RoundedRectangleBorder(radius=10),
                            padding=ft.Padding.symmetric(horizontal=36, vertical=18),
                        ),
                        on_click=self.avancar_passo,
                    ),
                    alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.only(top=10, bottom=12),
                ),
            ],
            visible=True,
            expand=True,
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

        # --- PASSO 2: DADOS DA AUTOMAÇÃO (COLUNA ÚNICA COM TÍTULO E DESCRIÇÃO EXPANDIDOS) ---
        self.title_input = ft.TextField(
            label="Título do Processo (SEI e Redmine)",
            border_radius=10,
            filled=True,
            prefix_icon=ft.Icons.TITLE,
            expand=True,
        )

        self.text_input = ft.TextField(
            label="Texto do Processo / Descrição da Tarefa",
            multiline=True,
            border_radius=10,
            filled=True,
            prefix_icon=ft.Icons.DESCRIPTION,
            min_lines=5,
            max_lines=14,
            expand=True,
        )

        self.prioridade_dropdown = ft.Dropdown(
            label="Prioridade (Redmine)",
            value="2",
            border_radius=10,
            filled=True,
            expand=True,
            options=[
                ft.dropdown.Option("1", "Baixa"),
                ft.dropdown.Option("2", "Normal"),
                ft.dropdown.Option("3", "Alta"),
                ft.dropdown.Option("4", "Urgente"),
                ft.dropdown.Option("5", "Imediata"),
            ],
        )

        self.migracao_caj_dropdown = ft.Dropdown(
            label="Migração CAJ (Redmine)",
            value="0",
            border_radius=10,
            filled=True,
            expand=True,
            options=[
                ft.dropdown.Option("0", "Não"),
                ft.dropdown.Option("1", "Sim"),
            ],
        )

        self.redmine_options_row = ft.Row(
            controls=[self.prioridade_dropdown, self.migracao_caj_dropdown],
            spacing=12,
            visible=True,
        )

        self._status_text = ft.Text(
            "Preencha os dados e clique em Iniciar Automação.",
            size=13,
            color=ft.Colors.SECONDARY,
        )
        self._progress = ft.ProgressBar(visible=False)

        self._result_text = ft.Text("", size=13, selectable=True)
        self._btn_copy_sei = ft.OutlinedButton(
            "Copiar Nº SEI",
            icon=ft.Icons.CONTENT_COPY,
            visible=False,
            on_click=self._copy_sei_number,
        )
        self._result_card = ft.Container(
            content=ft.Column(
                controls=[self._result_text, self._btn_copy_sei],
                spacing=8,
            ),
            padding=12,
            border_radius=10,
            border=ft.Border.all(1, ft.Colors.GREEN_400),
            visible=False,
        )

        self._btn_start = ft.Button(
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.PLAY_ARROW, color=ft.Colors.WHITE),
                    ft.Text(
                        "Iniciar Automação",
                        color=ft.Colors.WHITE,
                        weight=ft.FontWeight.BOLD,
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            style=ft.ButtonStyle(
                bgcolor=ft.Colors.ORANGE_600,
                padding=ft.Padding.all(20),
                shape=ft.RoundedRectangleBorder(radius=10),
            ),
            on_click=self._on_start,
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
                            "Dados da Automação (SEI DMA + Redmine)",
                            size=24,
                            weight=ft.FontWeight.BOLD,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.START,
                ),
                ft.Row(controls=[self.title_input]),
                ft.Row(controls=[self.text_input]),
                self.redmine_options_row,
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
                        self._btn_start,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                self._status_text,
                self._progress,
                self._result_card,
            ],
            visible=False,
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        )

        content = ft.Column(
            controls=[self.login_step, self.automacao_step],
            expand=True,
            spacing=0,
        )

        return MainLayout(page=self.page, content=content, router=self.router)

    async def _on_start(self, e):
        self._loop = asyncio.get_event_loop()
        titulo = (self.title_input.value or "").strip()
        texto = (self.text_input.value or "").strip()
        if not titulo or not texto:
            self.controller._show_snack("Preencha o título e o texto!")
            return

        self._btn_start.disabled = True
        self._progress.visible = True
        self._result_card.visible = False
        self._status_text.value = "Iniciando automação SEI + Redmine..."
        self._status_text.color = ft.Colors.SECONDARY
        self.page.update()

        self.controller.start_automation(
            titulo,
            texto,
            abrir_redmine=bool(self.redmine_switch.value),
            prioridade=self.prioridade_dropdown.value or "2",
            migracao_caj=self.migracao_caj_dropdown.value or "0",
        )

    def avancar_passo(self, e):
        sucesso_sei = self.controller.save_credentials(
            self.user_input.value, self.pass_input.value, self.system_name
        )
        if not sucesso_sei:
            return

        if self.redmine_switch.value:
            sucesso_redmine = self.controller.save_credentials(
                self.redmine_user_input.value,
                self.redmine_pass_input.value,
                self.redmine_system_name,
            )
            if not sucesso_redmine:
                return

        self.redmine_options_row.visible = bool(self.redmine_switch.value)
        self.login_step.visible = False
        self.automacao_step.visible = True
        self.page.update()

    def voltar_passo(self, e):
        self.automacao_step.visible = False
        self.login_step.visible = True
        self.page.update()
