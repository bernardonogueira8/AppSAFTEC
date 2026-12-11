import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from core import datetime, os, pd, sync_playwright
from core.logger import get_logger
from core.notifications import show_snack
from core.paths import get_app_data_dir, get_firefox_executable_path
from models.emailceaf_model import EmailceafModel

logger = get_logger("EmailceafController")

OUTLOOK_MAIL_URL = "https://outlook.cloud.microsoft/mail/"

COL_BI = "Nome da Unidade na planilha BI"
COL_AVALIADA = "Nome da Unidade na Planilha Avaliada"
COL_EMAILS = "Emails"
COL_STATUS_ENVIO = "Status do envio"

_EXCEL_EXTS = (".xlsx", ".xls")
_REPORT_PREFIX = "relatorio_envio_email_ceaf_"
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*]+')


def normalize_text(value: str) -> str:
    """Normaliza texto removendo acentos, espaços extras e unificando hifens/travessões."""
    if not value:
        return ""
    text = str(value).strip()
    text = text.replace("–", "-").replace("—", "-")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\s+", " ", text)
    return text.lower().strip()


def strip_excel_ext(filename: str) -> str:
    """Remove extensão .xlsx ou .xls do final de um nome de arquivo."""
    text = str(filename).strip()
    lower = text.lower()
    for ext in _EXCEL_EXTS:
        if lower.endswith(ext):
            return text[: -len(ext)].strip()
    return text


def parse_emails(raw_value) -> list[str]:
    """Extrai e valida lista única de e-mails separados por vírgula ou ponto e vírgula."""
    if raw_value is None or (isinstance(raw_value, float) and pd.isna(raw_value)):
        return []
    parts = re.split(r"[,;]+", str(raw_value))
    valid: list[str] = []
    seen: set[str] = set()
    for part in parts:
        email = part.strip()
        if not email:
            continue
        low = email.lower()
        if _EMAIL_RE.match(email) and low not in seen:
            seen.add(low)
            valid.append(email)
    return valid


def render_template_text(template: str, unidade: str) -> str:
    """Substitui o placeholder {unidade} de forma segura (sem quebrar com outras chaves)."""
    return (template or "").replace("{unidade}", unidade)


def _find_column(columns: list[str], target: str) -> str | None:
    """Localiza o nome real de uma coluna comparando sem acentos/caixa/espaços extras."""
    target_norm = normalize_text(target)
    for col in columns:
        if normalize_text(col) == target_norm:
            return col
    return None


def _evaluate_send_status(raw_value) -> tuple[bool, str]:
    """
    Avalia o valor da coluna 'Status do envio'.
    Retorna (pode_enviar, motivo_pulo).
    """
    if raw_value is None or (isinstance(raw_value, float) and pd.isna(raw_value)):
        return False, "Status do envio vazio (use 'Enviar' ou 'Não enviar')"

    text = str(raw_value).strip()
    if not text:
        return False, "Status do envio vazio (use 'Enviar' ou 'Não enviar')"

    norm = normalize_text(text)
    if norm == "enviar":
        return True, ""
    if norm == "nao enviar":
        return False, "Marcado como 'Não enviar' na planilha controle"
    return (
        False,
        f"Status do envio não autorizado ('{text}' — use 'Enviar' ou 'Não enviar')",
    )


def _list_excel_files(directory: str) -> list[Path]:
    """Lista arquivos .xlsx/.xls em um diretório ignorando temporários (~$)."""
    folder = Path(directory)
    if not folder.is_dir():
        raise ValueError(f"Diretório inválido ou inexistente: {directory}")

    files = []
    for entry in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        if entry.name.startswith("~$"):
            continue
        if entry.name.lower().startswith(_REPORT_PREFIX):
            continue
        if entry.suffix.lower() in _EXCEL_EXTS:
            files.append(entry)
    return files


def _find_file_by_prefix(
    target_name: str, files: list[Path], origem_label: str
) -> tuple[Path | None, str | None]:
    """
    Procura na pasta um arquivo .xlsx/.xls cujo nome (sem extensão, normalizado)
    seja igual ou comece com a nomenclatura informada na planilha controle.
    Retorna (arquivo_encontrado, mensagem_de_erro_ou_None).
    """
    raw_stem = strip_excel_ext(target_name)
    prefix_norm = normalize_text(raw_stem)
    sanitized_norm = normalize_text(_INVALID_FILENAME_CHARS.sub("_", raw_stem))
    if not prefix_norm:
        return None, f"Sem nome na coluna {origem_label}"

    exact_matches: list[Path] = []
    prefix_matches: list[Path] = []

    for file_path in files:
        stem_norm = normalize_text(file_path.stem)
        if stem_norm == prefix_norm or stem_norm == sanitized_norm:
            exact_matches.append(file_path)
        elif stem_norm.startswith(prefix_norm) or (
            sanitized_norm and stem_norm.startswith(sanitized_norm)
        ):
            prefix_matches.append(file_path)

    if len(exact_matches) == 1:
        return exact_matches[0], None
    if len(exact_matches) > 1:
        return None, f"Múltiplos arquivos exatos ({origem_label}) para '{raw_stem}'"
    if len(prefix_matches) == 1:
        return prefix_matches[0], None
    if len(prefix_matches) > 1:
        nomes = ", ".join(p.name for p in prefix_matches[:3])
        return None, f"Múltiplos arquivos ({origem_label}) com mesmo prefixo ({nomes})"
    return None, f"Planilha ({origem_label}) não encontrada"


@dataclass
class DispatchItem:
    unidade: str
    emails: list[str]
    anexos: list[Path] = field(default_factory=list)
    pronto: bool = False
    motivo: str = ""
    status: str = "PENDENTE"
    detalhes: str = ""


class EmailceafController:
    """
    Controller for emailceaf page (Programação Regular e Complementar de E-mails CEAF).
    """

    def __init__(self, page=None, db_connection=None, model=None):
        self.page = page
        self.model = model or EmailceafModel(db_connection)

        # Callbacks de UI (substituídos pela View)
        self.on_progress = lambda pct: None
        self.on_status = lambda msg: None
        self.on_done = lambda output_dir, summary="": None
        self.on_error = lambda msg: None

        # Estado da automação
        self._file_path: str | None = None
        self._pasta1_path: str | None = None
        self._pasta2_path: str | None = None
        self._tipo_programacao: str = "complementar"
        self._email_subject: str = ""
        self._email_body: str = ""

    def get_title(self):
        return "Automação: Programação Regular e Complementar de E-mails CEAF"

    def load_saved_credentials(self, system_name="E-mail"):
        try:
            return self.model.buscar_credenciais(system_name)
        except Exception as e:
            logger.error(f"Erro ao buscar credenciais: {e}")
            self._show_snack(f"Erro ao buscar: {e}")
            return None

    def save_credentials(self, username, password, system_name="E-mail"):
        if not username or not password:
            self._show_snack("Preencha e-mail e senha!")
            return False

        try:
            self.model.salvar_credenciais(username, password, system_name)
            self._show_snack(f"Credenciais do {system_name} salvas!")
            return True
        except Exception as e:
            logger.error(f"Erro ao salvar credenciais: {e}")
            self._show_snack(f"Erro ao salvar: {e}")
            return False

    def _show_snack(self, message):
        show_snack(self.page, message)

    # --- Setters ---
    def set_file_path(self, path: str | None):
        self._file_path = path

    def set_pasta1_path(self, path: str | None):
        self._pasta1_path = path

    def set_pasta2_path(self, path: str | None):
        self._pasta2_path = path

    def set_tipo_programacao(self, tipo: str):
        self._tipo_programacao = tipo

    def set_email_subject(self, subject: str):
        self._email_subject = (subject or "").strip()

    def set_email_body(self, body: str):
        self._email_body = (body or "").strip()

    # --- Validação e Motor de Correspondência (Prévia / Dry-Run) ---
    def _validate_inputs(self, require_message: bool = True):
        if not self._file_path:
            raise ValueError("A planilha de controle não foi informada.")
        if not self._pasta1_path:
            raise ValueError("A pasta das planilhas da unidade não foi informada.")
        if self._tipo_programacao not in ("regular", "complementar"):
            raise ValueError("Selecione o tipo de programação (Regular ou Complementar).")
        if self._tipo_programacao == "regular" and not self._pasta2_path:
            raise ValueError(
                "A pasta das planilhas do BI é obrigatória para programação regular."
            )
        if require_message:
            if not self._email_subject:
                raise ValueError("Preencha o título (assunto) do e-mail.")
            if not self._email_body:
                raise ValueError("Preencha o corpo do e-mail.")

    @staticmethod
    def build_dispatch_plan(
        control_file: str,
        pasta_unidade: str,
        tipo_programacao: str,
        pasta_bi: str | None = None,
    ) -> list[DispatchItem]:
        """
        Cruza a Planilha Controle com as pastas selecionadas e retorna a lista
        de itens prontos para envio e itens que serão pulados (com motivo).
        """
        df = pd.read_excel(control_file)
        df.columns = [str(col).strip() for col in df.columns]

        required = [COL_AVALIADA, COL_EMAILS]
        if tipo_programacao == "regular":
            required.append(COL_BI)

        faltantes = [col for col in required if col not in df.columns]
        if faltantes:
            raise ValueError(
                f"A planilha de controle não possui as colunas obrigatórias: {', '.join(faltantes)}."
            )

        files_unidade = _list_excel_files(pasta_unidade)
        files_bi = _list_excel_files(pasta_bi) if tipo_programacao == "regular" and pasta_bi else []
        col_status = _find_column(list(df.columns), COL_STATUS_ENVIO)

        items: list[DispatchItem] = []

        for _, row in df.iterrows():
            raw_av = row.get(COL_AVALIADA)
            raw_bi = row.get(COL_BI) if COL_BI in df.columns else None

            nome_av = "" if pd.isna(raw_av) else str(raw_av).strip()
            nome_bi = "" if raw_bi is None or pd.isna(raw_bi) else str(raw_bi).strip()
            nome_bi_limpo = strip_excel_ext(nome_bi)
            unidade_label = nome_av or nome_bi_limpo or "(Sem identificação)"

            emails = parse_emails(row.get(COL_EMAILS))
            motivos: list[str] = []
            observacoes: list[str] = []
            anexos: list[Path] = []

            if col_status is not None:
                pode_enviar, status_motivo = _evaluate_send_status(row.get(col_status))
                if not pode_enviar:
                    items.append(
                        DispatchItem(
                            unidade=unidade_label,
                            emails=emails,
                            anexos=[],
                            pronto=False,
                            motivo=status_motivo,
                            status="PULADO",
                            detalhes=status_motivo,
                        )
                    )
                    continue

            if not emails:
                motivos.append("Sem e-mail válido na coluna Emails")

            if tipo_programacao == "complementar":
                if not nome_av:
                    motivos.append("Sem nome na coluna Planilha Avaliada")
                else:
                    arq_unidade, un_err = _find_file_by_prefix(
                        nome_av, files_unidade, "Unidade"
                    )
                    if arq_unidade:
                        anexos.append(arq_unidade)
                    else:
                        motivos.append(un_err or "Planilha da unidade não encontrada")
            else:
                # Programação Regular: aceita (Unidade + BI) ou apenas BI
                arq_unidade = None
                un_err = None
                if nome_av:
                    arq_unidade, un_err = _find_file_by_prefix(
                        nome_av, files_unidade, "Unidade"
                    )

                arq_bi, bi_err = _find_file_by_prefix(nome_bi, files_bi, "BI")

                if un_err and "Múltiplos arquivos" in un_err:
                    motivos.append(un_err)
                elif arq_unidade:
                    anexos.append(arq_unidade)

                if arq_bi:
                    anexos.append(arq_bi)
                else:
                    motivos.append(bi_err or "Planilha do BI não encontrada")

                # Se na Regular existir apenas a planilha BI, envia só ela e usa o nome da coluna BI em {unidade}
                if arq_bi and not arq_unidade and not motivos:
                    unidade_label = nome_bi_limpo or unidade_label
                    observacoes.append("Apenas planilha BI")

            pronto = len(motivos) == 0 and len(anexos) > 0
            detalhe_texto = "; ".join(motivos) if motivos else "; ".join(observacoes)
            items.append(
                DispatchItem(
                    unidade=unidade_label,
                    emails=emails,
                    anexos=anexos,
                    pronto=pronto,
                    motivo=detalhe_texto,
                    status="PRONTO" if pronto else "PULADO",
                    detalhes=detalhe_texto,
                )
            )

        return items

    def preview_matches(self) -> list[DispatchItem]:
        """Executa o cruzamento de arquivos sem abrir o navegador (modo prévia)."""
        self._validate_inputs(require_message=False)
        return self.build_dispatch_plan(
            control_file=self._file_path,
            pasta_unidade=self._pasta1_path,
            tipo_programacao=self._tipo_programacao,
            pasta_bi=self._pasta2_path,
        )

    @staticmethod
    def write_report_xlsx(output_dir: str, items: list[DispatchItem]) -> Path:
        """Gera relatório formatado em .xlsx com o resultado do envio em lote."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = Path(output_dir) / f"{_REPORT_PREFIX}{timestamp}.xlsx"

        wb = Workbook()
        ws = wb.active
        ws.title = "Relatorio_Envio"

        headers = ["Unidade", "Emails", "Status", "Anexos", "Detalhes", "Horario"]
        ws.append(headers)

        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF", size=11)
        thin_side = Side(style="thin", color="D9D9D9")
        border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        status_fills = {
            "ENVIADO": PatternFill(start_color="D9EAD3", end_color="D9EAD3", fill_type="solid"),
            "PULADO": PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid"),
            "ERRO": PatternFill(start_color="F4CCCC", end_color="F4CCCC", fill_type="solid"),
        }

        now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        for item in items:
            ws.append(
                [
                    item.unidade,
                    ", ".join(item.emails),
                    item.status,
                    " | ".join(p.name for p in item.anexos),
                    item.detalhes or item.motivo,
                    now_str,
                ]
            )

        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border

        for row_idx in range(2, ws.max_row + 1):
            status_val = str(ws.cell(row=row_idx, column=3).value or "").upper()
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.border = border
                cell.alignment = Alignment(
                    horizontal="center" if col_idx in (3, 6) else "left",
                    vertical="center",
                    wrap_text=True,
                )
                if col_idx == 3 and status_val in status_fills:
                    cell.fill = status_fills[status_val]
                    cell.font = Font(bold=True)

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"

        for col_idx in range(1, len(headers) + 1):
            max_len = max(
                len(str(ws.cell(row=r, column=col_idx).value or ""))
                for r in range(1, ws.max_row + 1)
            )
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 14), 60)

        wb.save(report_path)
        return report_path

    # --- Automação Playwright (Outlook Web: outlook.cloud.microsoft) ---
    @staticmethod
    def _get_new_mail_button(page):
        return page.get_by_role(
            "button",
            name=re.compile(r"^(Novo(\s+e-?mail)?|New(\s+mail)?)$", re.I),
        ).first

    @staticmethod
    def _get_send_button(page):
        return page.get_by_role(
            "button",
            name=re.compile(r"^\s*(Enviar|Send)(\s*\(.*\))?\s*$", re.I),
        ).first

    def _login_outlook(self, page, email: str, password: str):
        self.on_status("Acessando Outlook Web...")
        page.goto(OUTLOOK_MAIL_URL, wait_until="domcontentloaded")

        new_mail_btn = self._get_new_mail_button(page)
        email_input = page.locator('input[type="email"], input[name="loginfmt"]').first
        pass_input = page.locator('input[type="password"], input[name="passwd"]').first
        submit_btn = page.locator("#idSIButton9").first
        kmsi_check = page.locator("#KmsiCheckboxField").first
        account_tile = page.locator(f'[data-test-id="{email}"]').first

        email_submitted = False
        password_submitted = False
        kmsi_clicked = False

        deadline_ms = 180_000
        step_ms = 700
        elapsed = 0

        while elapsed < deadline_ms:
            # 1. Caixa de entrada carregada -> pronto!
            try:
                if new_mail_btn.is_visible():
                    logger.info("Caixa de entrada do Outlook Web carregada.")
                    return
            except Exception:
                pass

            # 2. Tela "Escolha uma conta" (Pick an account)
            try:
                if not email_submitted and account_tile.is_visible():
                    logger.info("Selecionando conta salva na tela Microsoft...")
                    account_tile.click()
                    email_submitted = True
                    page.wait_for_timeout(1200)
                    elapsed += 1200
                    continue
            except Exception:
                pass

            # 3. Tela de E-mail
            try:
                if not email_submitted and email_input.is_visible():
                    self.on_status("Preenchendo e-mail no login Microsoft...")
                    email_input.click()
                    email_input.fill(email)
                    submit_btn.click()
                    email_submitted = True
                    page.wait_for_timeout(1200)
                    elapsed += 1200
                    continue
            except Exception:
                pass

            # 4. Tela de Senha (mesmo que o login tenha pulado direto para ela)
            try:
                if not password_submitted and pass_input.is_visible():
                    self.on_status("Preenchendo senha no login Microsoft...")
                    pass_input.click()
                    pass_input.fill(password)
                    submit_btn.click()
                    password_submitted = True
                    self.on_status(
                        "Aguardando caixa de entrada (aprove o MFA no celular se solicitado)..."
                    )
                    page.wait_for_timeout(1500)
                    elapsed += 1500
                    continue
            except Exception:
                pass

            # 5. Tela "Manter conectado?" / "Stay signed in?"
            try:
                if not kmsi_clicked and kmsi_check.is_visible():
                    submit_btn.click()
                    kmsi_clicked = True
                    page.wait_for_timeout(1200)
                    elapsed += 1200
                    continue
            except Exception:
                pass

            page.wait_for_timeout(step_ms)
            elapsed += step_ms

        raise TimeoutError(
            "Tempo esgotado aguardando a caixa de entrada do Outlook Web carregar."
        )

    def _attach_files_outlook(self, page, attachments: list[Path]):
        file_paths = [str(p.resolve()) for p in attachments]

        attached_via_chooser = False
        try:
            attach_btn = page.get_by_role(
                "button", name=re.compile(r"Anexar|Attach", re.I)
            ).first
            attach_btn.wait_for(state="visible", timeout=10000)
            attach_btn.click()

            browse_item = page.get_by_role(
                "menuitem",
                name=re.compile(
                    r"Navegar neste computador|Browse this computer|Carregar e compartilhar",
                    re.I,
                ),
            ).first
            browse_item.wait_for(state="visible", timeout=5000)

            with page.expect_file_chooser(timeout=10000) as fc_info:
                browse_item.click()
            fc_info.value.set_files(file_paths)
            attached_via_chooser = True
        except Exception as ex:
            logger.warning(f"Fallback para input[type=file] ao anexar: {ex}")

        if not attached_via_chooser:
            file_input = page.locator('input[type="file"]').last
            file_input.set_input_files(file_paths)

        # Aguarda cada anexo aparecer visível no painel de composição
        for path in attachments:
            page.get_by_text(path.name, exact=False).first.wait_for(
                state="visible", timeout=30000
            )

        self._wait_attachments_uploaded(page)

    def _wait_attachments_uploaded(self, page, timeout_ms: int = 90_000):
        """Aguarda todos os indicadores de carregamento/upload de anexos sumirem."""
        uploading_locator = page.locator(
            '[role="progressbar"], '
            '[aria-label*="Carregando" i], '
            '[aria-label*="Uploading" i], '
            '[title*="Carregando" i], '
            '[title*="Uploading" i]'
        )
        # Dá um breve tempo para o Outlook renderizar o progressbar do upload
        page.wait_for_timeout(1200)

        elapsed = 0
        step_ms = 500
        stable_checks = 0
        while elapsed < timeout_ms:
            try:
                visible_count = 0
                total = uploading_locator.count()
                for idx in range(total):
                    if uploading_locator.nth(idx).is_visible():
                        visible_count += 1
            except Exception:
                visible_count = 0

            if visible_count == 0:
                stable_checks += 1
                # Exige 3 leituras consecutivas (~1.5s) sem barra de progresso
                if stable_checks >= 3:
                    return
            else:
                stable_checks = 0

            page.wait_for_timeout(step_ms)
            elapsed += step_ms

    def _dismiss_wait_to_send_dialog(self, page) -> bool:
        """
        Detecta e fecha o diálogo 'Aguarde para enviar' caso o Outlook ainda esteja
        concluindo o upload dos anexos. Retorna True se o diálogo foi encontrado.
        """
        wait_dialog = page.get_by_text(
            re.compile(
                r"Aguarde para enviar|ainda est[aã]o sendo carregados|Wait to send|still uploading",
                re.I,
            )
        ).first
        try:
            if not wait_dialog.is_visible():
                return False
        except Exception:
            return False

        logger.info("Diálogo 'Aguarde para enviar' detectado; aguardando upload dos anexos...")
        for btn_name in ("OK", "Ok", "Fechar", "Close"):
            try:
                btn = page.get_by_role("button", name=btn_name, exact=True).last
                if btn.is_visible():
                    btn.click()
                    return True
            except Exception:
                pass
        page.keyboard.press("Escape")
        return True

    def _send_single_email(
        self, page, emails: list[str], subject: str, body: str, attachments: list[Path]
    ):
        logger.info("Abrindo novo e-mail...")
        new_mail_btn = self._get_new_mail_button(page)
        new_mail_btn.wait_for(state="visible", timeout=20000)
        new_mail_btn.click()

        # Destinatários ("Para") — no Outlook Web ';' converte em pílula sem espaço sobrando
        logger.info(f"Preenchendo destinatários ({len(emails)})...")
        to_input = page.get_by_label("Para", exact=True)
        to_input.wait_for(state="visible", timeout=15000)
        to_input.click()
        page.wait_for_timeout(300)
        for recipient in emails:
            page.keyboard.insert_text(recipient)
            page.keyboard.type(";")
            page.wait_for_timeout(300)
            page.keyboard.press("Enter")
            page.wait_for_timeout(400)

        # Assunto
        logger.info("Preenchendo assunto...")
        subject_input = page.get_by_role("textbox", name="Assunto")
        subject_input.click()
        subject_input.fill(subject)

        # Corpo da mensagem (preservando quebras de linha)
        logger.info("Preenchendo corpo da mensagem...")
        body_box = page.get_by_role("textbox", name="Corpo da mensagem")
        body_box.wait_for(state="visible", timeout=10000)
        body_box.click()
        lines = body.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        for idx, line in enumerate(lines):
            if line:
                page.keyboard.insert_text(line)
            if idx < len(lines) - 1:
                page.keyboard.press("Enter")

        # Anexos
        if attachments:
            logger.info(f"Anexando {len(attachments)} arquivo(s)...")
            self._attach_files_outlook(page, attachments)

        # Enviar com retry automático caso algum anexo ainda esteja finalizando upload
        send_btn = self._get_send_button(page)
        for attempt in range(1, 13):
            send_btn.wait_for(state="visible", timeout=10000)
            logger.info(f"Clicando em Enviar (tentativa {attempt}/12)...")
            send_btn.click()
            page.wait_for_timeout(1500)

            if self._dismiss_wait_to_send_dialog(page):
                self.on_status(
                    f"Aguardando término do upload dos anexos (tentativa {attempt}/12)..."
                )
                page.wait_for_timeout(2500)
                self._wait_attachments_uploaded(page, timeout_ms=30_000)
                continue

            # Aguarda o painel de composição fechar (confirmação de envio)
            try:
                subject_input.wait_for(state="hidden", timeout=15000)
                return
            except Exception:
                if self._dismiss_wait_to_send_dialog(page):
                    page.wait_for_timeout(2500)
                    continue
                if not subject_input.is_visible():
                    return

        raise TimeoutError(
            "Não foi possível concluir o envio após aguardar o upload dos anexos."
        )

    # --- Execução Principal ---
    def start_processing(self):
        """
        Executa o cruzamento e o disparo real via Outlook Web (Playwright Firefox).
        Chamada em thread executor pela View para não travar a interface.
        """
        try:
            self._validate_inputs(require_message=True)
            credentials = self.load_saved_credentials("E-mail")
            if not credentials:
                raise ValueError(
                    "Credenciais de e-mail não encontradas. Salve-as na etapa de login."
                )

            self.on_status("Verificando correspondência de planilhas...")
            self.on_progress(0.05)

            items = self.build_dispatch_plan(
                control_file=self._file_path,
                pasta_unidade=self._pasta1_path,
                tipo_programacao=self._tipo_programacao,
                pasta_bi=self._pasta2_path,
            )

            prontos = [item for item in items if item.pronto]
            pulados = [item for item in items if not item.pronto]

            if not prontos:
                report = self.write_report_xlsx(self._pasta1_path, items)
                raise ValueError(
                    f"Nenhuma unidade pronta para envio ({len(pulados)} puladas). "
                    f"Confira o relatório gerado: {report.name}"
                )

            self.on_status(
                f"{len(prontos)} unidades prontas para envio ({len(pulados)} puladas). Abrindo Firefox..."
            )
            self.on_progress(0.1)

            safe_profile = re.sub(r"[^a-zA-Z0-9._-]+", "_", credentials[0].strip().lower())
            profile_dir = (
                get_app_data_dir() / "playwright_outlook_profile" / (safe_profile or "default")
            )
            os.makedirs(profile_dir, exist_ok=True)

            enviados = 0
            erros = 0

            launch_kwargs = {
                "user_data_dir": str(profile_dir),
                "headless": False,
                "slow_mo": 300,
            }
            firefox_exe = get_firefox_executable_path()
            if firefox_exe:
                launch_kwargs["executable_path"] = firefox_exe

            with sync_playwright() as p:
                context = p.firefox.launch_persistent_context(**launch_kwargs)
                try:
                    page = context.pages[0] if context.pages else context.new_page()
                    self._login_outlook(page, credentials[0], credentials[1])

                    total = len(prontos)
                    for idx, item in enumerate(prontos, start=1):
                        pct = 0.15 + (idx / total) * 0.80
                        self.on_progress(pct)
                        self.on_status(
                            f"Enviando ({idx}/{total}): {item.unidade}..."
                        )

                        subject = render_template_text(self._email_subject, item.unidade)
                        body = render_template_text(self._email_body, item.unidade)

                        try:
                            self._send_single_email(
                                page,
                                emails=item.emails,
                                subject=subject,
                                body=body,
                                attachments=item.anexos,
                            )
                            item.status = "ENVIADO"
                            item.detalhes = f"Assunto: {subject}"
                            enviados += 1
                            logger.info(
                                f"E-mail enviado para {item.unidade} ({', '.join(item.emails)})"
                            )
                        except Exception as send_err:
                            err_msg = str(send_err)
                            item.status = "ERRO"
                            item.detalhes = err_msg
                            erros += 1
                            logger.error(
                                f"Falha ao enviar e-mail para {item.unidade}: {err_msg}"
                            )
                            if "has been closed" in err_msg.lower():
                                logger.warning(
                                    "Navegador fechado pelo usuário. Interrompendo envio restante."
                                )
                                break
                finally:
                    context.close()

            self.on_status("Gerando relatório Excel (.xlsx) de envio...")
            report_path = self.write_report_xlsx(self._pasta1_path, items)
            self.on_progress(1.0)

            summary = (
                f"Concluído: {enviados} enviados, {len(pulados)} pulados, {erros} erros. "
                f"Relatório: {report_path.name}"
            )
            self.on_done(self._pasta1_path, summary)

        except Exception as e:
            logger.error(f"Erro no envio de e-mails CEAF: {e}")
            self.on_error(str(e))
