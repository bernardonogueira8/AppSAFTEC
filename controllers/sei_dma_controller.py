import re
from typing import Callable

from core import sync_playwright, threading
from core.logger import get_logger
from core.notifications import show_error_snack, show_snack
from core.paths import get_firefox_executable_path
from models.sei_dma_model import Sei_dmaModel

logger = get_logger("SeiDmaController")

REDMINE_LOGIN_URL = "https://redmine.saude.ba.gov.br/login"
REDMINE_NEW_ISSUE_URL = (
    "https://redmine.saude.ba.gov.br/projects/afsesab-time-ageis/issues/new"
)

SEI_NUMBER_RE = re.compile(r"\d{3}\.\d{4}\.\d{4}\.\d{7}-\d{2}")
REDMINE_ISSUE_URL_RE = re.compile(r"/issues/(\d+)")


def extract_sei_number_from_text(text: str) -> str | None:
    """Extrai o número de processo SEI no formato NNN.NNNN.NNNN.NNNNNNN-NN."""
    if not text:
        return None
    match = SEI_NUMBER_RE.search(str(text))
    return match.group(0) if match else None


def extract_redmine_issue_id(url: str) -> str | None:
    """Extrai o ID da tarefa criada a partir da URL final do Redmine."""
    if not url:
        return None
    match = REDMINE_ISSUE_URL_RE.search(str(url))
    return match.group(1) if match else None


class SeiDmaController:
    """
    Controller for sei_dma page (SEI 5.0 + criação de tarefa no Redmine).
    """

    def __init__(self, page, db_connection=None, model=None):
        self.page = page
        self.model = model or Sei_dmaModel(db_connection)
        self.on_status: Callable | None = None
        self.on_done: Callable | None = None
        self.on_error: Callable | None = None

    def get_title(self):
        return "Automação: SEI DMA + Redmine"

    def load_saved_credentials(self, system_name):
        try:
            return self.model.buscar_credenciais(system_name)
        except Exception as e:
            logger.error(f"Erro ao buscar credenciais ({system_name}): {e}")
            return None

    def save_credentials(self, username, password, system_name):
        if not username or not password:
            self._show_snack(f"Preencha usuário e senha do {system_name}!")
            return False

        try:
            self.model.salvar_credenciais(username, password, system_name)
            self._show_snack(f"Credenciais do {system_name} salvas!")
            return True
        except Exception as e:
            logger.error(f"Erro ao salvar credenciais ({system_name}): {e}")
            return False

    def _show_snack(self, message):
        """Método auxiliar para exibir alertas rápidos na tela."""
        show_snack(self.page, message)

    def _notify_status(self, message: str):
        logger.info(message)
        if self.on_status:
            self.on_status(message)

    def start_automation(
        self,
        titulo: str,
        texto: str,
        *,
        abrir_redmine: bool = True,
        prioridade: str = "2",
        migracao_caj: str = "0",
    ):
        sei_credentials = self.load_saved_credentials("SEI")
        if not sei_credentials:
            self._show_snack("Credenciais do SEI não encontradas. Salve-as primeiro!")
            return

        redmine_credentials = None
        if abrir_redmine:
            redmine_credentials = self.load_saved_credentials("Redmine")
            if not redmine_credentials:
                self._show_snack(
                    "Credenciais do Redmine não encontradas. Volte e salve-as primeiro!"
                )
                return

        if not titulo or not texto:
            self._show_snack("Preencha o título e o texto!")
            return

        self._show_snack("Iniciando automação Playwright...")

        automacao_thread = threading.Thread(
            target=self._run_playwright_script,
            args=(
                sei_credentials[0],
                sei_credentials[1],
                titulo.strip(),
                texto.strip(),
                abrir_redmine,
                redmine_credentials,
                prioridade,
                migracao_caj,
            ),
            daemon=True,
        )
        automacao_thread.start()

    def _run_playwright_script(
        self,
        username: str,
        password: str,
        titulo: str,
        texto: str,
        abrir_redmine: bool = True,
        redmine_credentials: tuple[str, str] | None = None,
        prioridade: str = "2",
        migracao_caj: str = "0",
    ):
        """Executa a rotina no SEI e, opcionalmente, cria a tarefa vinculada no Redmine."""
        self._notify_status("Abrindo Firefox...")
        try:
            launch_kwargs = {"headless": False, "slow_mo": 500}
            firefox_exe = get_firefox_executable_path()
            if firefox_exe:
                launch_kwargs["executable_path"] = firefox_exe

            numero_sei = ""
            issue_id = None
            issue_url = None

            with sync_playwright() as p:
                browser = p.firefox.launch(**launch_kwargs)
                try:
                    page = browser.new_page()

                    self._notify_status("Fazendo login no SEI...")
                    self.login_sei(page, username, password)

                    self._notify_status("Criando processo, despacho e bloco de assinatura no SEI...")
                    numero_sei = self.create_process(page, titulo, texto)
                    logger.info(f"Número SEI capturado: {numero_sei}")

                    if abrir_redmine and redmine_credentials:
                        if not numero_sei:
                            raise RuntimeError(
                                "Processo criado no SEI, mas não foi possível capturar o número do processo SEI na árvore."
                            )

                        self._notify_status(
                            f"Processo SEI {numero_sei} criado. Fazendo login no Redmine..."
                        )
                        redmine_page = browser.new_page()
                        self.login_redmine(
                            redmine_page,
                            redmine_credentials[0],
                            redmine_credentials[1],
                        )

                        self._notify_status("Criando tarefa no Redmine...")
                        issue_id, issue_url = self.create_redmine_issue(
                            redmine_page,
                            title=titulo,
                            description=texto,
                            numero_sei=numero_sei,
                            prioridade=prioridade,
                            migracao_caj=migracao_caj,
                        )
                        logger.info(
                            f"Tarefa Redmine criada: #{issue_id or '?'} ({issue_url})"
                        )
                finally:
                    browser.close()

            resumo = f"Processo SEI {numero_sei} criado com sucesso!"
            if issue_id:
                resumo = f"SEI {numero_sei} e tarefa Redmine #{issue_id} criados com sucesso!"
            elif abrir_redmine:
                resumo = f"SEI {numero_sei} e tarefa no Redmine criados com sucesso!"

            self._show_snack(resumo)
            if self.on_done:
                self.on_done(numero_sei, issue_id, issue_url, resumo)

        except Exception as e:
            logger.error(f"Erro na automação SEI DMA: {e}")
            show_error_snack(self.page, f"Erro na automação SEI DMA: {e}")
            if self.on_error:
                self.on_error(str(e))

    def formatar_para_sei(self, content):
        if not content:
            return ""

        content = content.replace("    ", "&nbsp;&nbsp;&nbsp;&nbsp;")
        content = content.replace("\r\n", "\n").replace("\r", "\n")
        linhas = content.split("\n")

        content_html = ""
        for linha in linhas:
            texto_linha = linha if linha.strip() else "<br/>"
            content_html += (
                f'<p class="Texto_Justificado_Recuo_Primeira_Linha">{texto_linha}</p>'
            )

        return content_html

    def inserir_conteudo_ck5(self, page1, content_html):
        page1.wait_for_selector(
            '[role="textbox"][aria-label="Corpo do Texto"]', timeout=10000
        )

        page1.wait_for_function(
            """
            () => {
                const el = document.querySelector('[role="textbox"][aria-label="Corpo do Texto"]');
                if (!el) return false;
                const texto = el.innerText.trim();
                return texto.length > 0;
            }
        """,
            timeout=10000,
        )

        page1.locator('[role="textbox"][aria-label="Corpo do Texto"]').click()
        page1.wait_for_timeout(800)

        page1.locator('[role="textbox"][aria-label="Corpo do Texto"]').press("Control+a")
        page1.wait_for_timeout(300)
        page1.locator('[role="textbox"][aria-label="Corpo do Texto"]').press("Delete")
        page1.wait_for_timeout(300)

        resultado = page1.evaluate(
            """
            async (html) => {
                const el = document.querySelector('[role="textbox"][aria-label="Corpo do Texto"]');
                el.focus();

                const temp = document.createElement('div');
                temp.innerHTML = html;

                try {
                    const blob = new Blob([html], { type: 'text/html' });
                    const item = new ClipboardItem({ 'text/html': blob });
                    await navigator.clipboard.write([item]);
                    document.execCommand('paste');
                    return 'OK: clipboard paste';
                } catch(e) {
                    el.innerHTML = html;
                    ['input', 'keyup', 'change'].forEach(ev =>
                        el.dispatchEvent(new Event(ev, { bubbles: true }))
                    );
                    return 'OK: fallback eventos - ' + e.message;
                }
            }
        """,
            content_html,
        )

        logger.info(f"CK5 resultado: {resultado}")
        page1.wait_for_timeout(1000)

        conteudo_atual = page1.evaluate(
            """
            () => document.querySelector('[role="textbox"][aria-label="Corpo do Texto"]').innerHTML
        """
        )
        logger.debug(f"Conteúdo atual: {conteudo_atual[:300]}")

    def login_sei(self, page, username, password):
        page.goto("https://seibahia.ba.gov.br")
        page.get_by_role("textbox", name="Usuário").fill(username)
        page.get_by_role("textbox", name="Senha").fill(password)
        page.locator("#selOrgao").select_option("23")
        page.get_by_role("button", name="ACESSAR").click()

    def extract_sei_number(self, page) -> str:
        """
        Captura o número do processo SEI exibido no nó raiz da árvore (`iframe[name="ifrArvore"]`).
        """
        arvore_frame = page.frame_locator('iframe[name="ifrArvore"]')

        # 1. Tenta o link/span raiz do processo (acao=arvore_visualizar / infraArvoreNoSelecionado)
        selectors = [
            'a.infraArvoreNo[href*="acao=arvore_visualizar"]',
            "span.infraArvoreNoSelecionado",
            "a.infraArvoreNo",
        ]
        for selector in selectors:
            try:
                loc = arvore_frame.locator(selector).first
                loc.wait_for(state="visible", timeout=8000)
                text = loc.inner_text(timeout=3000)
                numero = extract_sei_number_from_text(text)
                if numero:
                    return numero
            except Exception:
                continue

        # 2. Fallback: lê o texto inteiro do iframe da árvore
        try:
            body_text = arvore_frame.locator("body").inner_text(timeout=5000)
            numero = extract_sei_number_from_text(body_text)
            if numero:
                return numero
        except Exception:
            pass

        # 3. Fallback: tenta no título da página principal
        numero = extract_sei_number_from_text(page.title())
        return numero or ""

    def create_process(self, page, title, content) -> str:
        # 1. Criar Processo
        page.get_by_role("link", name="Iniciar Processo").click()
        page.get_by_role(
            "link", name="Documento tramitável: Comunicação Interna"
        ).click()
        page.get_by_role("textbox", name="Especificação:").click()
        page.get_by_role("textbox", name="Especificação:").fill(title)
        page.locator("#divInfraBarraComandosSuperior").get_by_role(
            "button", name="Salvar"
        ).click()

        # Captura o número SEI assim que a árvore do processo carrega
        numero_sei = self.extract_sei_number(page)

        # 2. Incluir em Tag (Marcador TI/DMA)
        conteudo_frame = page.locator('iframe[name="ifrConteudoVisualizacao"]').content_frame
        vis_frame = conteudo_frame.locator('iframe[name="ifrVisualizacao"]').content_frame

        conteudo_frame.get_by_role("link", name="Gerenciar Marcador").click()
        vis_frame.locator("a").nth(1).click()
        vis_frame.locator("a").filter(has_text="TI/DMA").click()
        vis_frame.get_by_role("button", name="Salvar").click()

        # 3. Criando o Despacho
        conteudo_frame.get_by_role("link", name="Incluir Documento").click()
        vis_frame.get_by_role("link", name="Despacho").click()

        with page.expect_popup() as page1_info:
            vis_frame.locator("#divInfraBarraComandosSuperior").get_by_role(
                "button", name="Salvar"
            ).click()

        page1 = page1_info.value

        page1.on(
            "console", lambda msg: logger.debug(f"[BROWSER] {msg.type}: {msg.text}")
        )

        # Preenche interessado
        page1.get_by_text("[Insira aqui o interessado]").click()
        page1.get_by_role("cell", name="[Insira aqui o interessado]").fill("CGTICS")

        # Insere conteúdo no editor CK5
        content_html = self.formatar_para_sei(content)
        self.inserir_conteudo_ck5(page1, content_html)

        page1.wait_for_timeout(2000)
        page1.get_by_role("button", name="Salvar").click()
        page1.close()

        # 4. Incluir em Bloco de Assinatura
        vis_frame.locator("html").click()
        conteudo_frame.get_by_role("link", name="Incluir em Bloco de Assinatura").click()
        vis_frame.get_by_role("button", name="Novo Bloco").click()
        vis_frame.get_by_role("textbox", name="Descrição:").click()
        vis_frame.get_by_role("textbox", name="Descrição:").fill(title)
        vis_frame.get_by_role("button", name="Salvar").click()
        vis_frame.get_by_role("button", name="Incluir", exact=True).click()

        # Segunda chance de captura caso a árvore ainda estivesse carregando antes
        if not numero_sei:
            numero_sei = self.extract_sei_number(page)

        return numero_sei

    # --- Integração Redmine ---
    def login_redmine(self, page, username: str, password: str):
        page.goto(REDMINE_LOGIN_URL, wait_until="domcontentloaded")

        login_input = page.locator("#username").first
        try:
            login_input.wait_for(state="visible", timeout=10000)
        except Exception:
            login_input = page.get_by_role("textbox", name="Login:")
            login_input.wait_for(state="visible", timeout=10000)

        login_input.click()
        login_input.fill(username)

        password_input = page.locator("#password").first
        try:
            password_input.wait_for(state="visible", timeout=5000)
        except Exception:
            password_input = page.get_by_role("textbox", name="Password:")

        password_input.click()
        password_input.fill(password)
        password_input.press("Enter")

        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(1500)

        # Verifica erro de autenticação no Redmine
        flash_error = page.locator("#flash_error").first
        try:
            if flash_error.is_visible():
                msg = flash_error.inner_text().strip()
                raise RuntimeError(f"Falha no login do Redmine: {msg}")
        except RuntimeError:
            raise
        except Exception:
            pass

        if "/login" in page.url:
            raise RuntimeError(
                "Não foi possível autenticar no Redmine. Verifique usuário e senha."
            )

    def create_redmine_issue(
        self,
        page,
        *,
        title: str,
        description: str,
        numero_sei: str,
        prioridade: str = "2",
        migracao_caj: str = "0",
    ) -> tuple[str | None, str]:
        page.goto(REDMINE_NEW_ISSUE_URL, wait_until="domcontentloaded")

        titulo_input = page.get_by_role("textbox", name="Título *")
        titulo_input.wait_for(state="visible", timeout=15000)
        titulo_input.click()
        titulo_input.fill(title)

        desc_input = page.get_by_role("textbox", name="Descrição *")
        desc_input.click()
        desc_input.fill(description)

        page.get_by_label("Prioridade *").select_option(str(prioridade))

        sei_input = page.get_by_role("textbox", name="Processo Sei *")
        sei_input.click()
        sei_input.fill(numero_sei)

        page.get_by_label("Migração CAJ *").select_option(str(migracao_caj))

        page.get_by_role("button", name="Criar", exact=True).click()
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(1500)

        # Verifica erro de validação do formulário do Redmine
        error_box = page.locator("#errorExplanation").first
        try:
            if error_box.is_visible():
                msg = error_box.inner_text().strip()
                raise RuntimeError(f"Erro ao criar tarefa no Redmine: {msg}")
        except RuntimeError:
            raise
        except Exception:
            pass

        issue_url = page.url
        issue_id = extract_redmine_issue_id(issue_url)
        return issue_id, issue_url
