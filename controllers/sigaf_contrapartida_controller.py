from core import pd, sync_playwright, threading
from core.logger import get_logger
from core.notifications import show_error_snack, show_snack
from core.paths import get_firefox_executable_path
from models.sigaf_contrapartida_model import Sigaf_contrapartidaModel

logger = get_logger("SigafContrapartidaController")

MUNICIPIO_NORMALIZACOES = {
    "CABACEIRA DO PARAGUACU": "CABACEIRAS DO PARAGUAÇU",
    "MARAGOJIPE": "MARAGOGIPE",
    "MUQUEM DO SAO FRANCISCO": "MUQUÉM DE SÃO FRANCISCO",
    "SÃO FELIX": "SAO FELIX",
    "São Felix": "Sao Felix",
    "SANTA CRUZ CABRALIA": "SANTA CRUZ",
    "SANTA CRUZ DA VITORIA": "SANTA CRUZ DA",
    "SANTA TERESINHA": "SANTA TEREZINHA",
}


class SigafContrapartidaController:
    """
    Controller for sigaf_contrapartida page
    """

    def __init__(self, page, db_connection=None, model=None):
        self.page = page
        self.model = model or Sigaf_contrapartidaModel(db_connection)

    def get_title(self):
        return "SIGAF: Repasse de Contrapartida"

    def load_saved_credentials(self, system_name):
        try:
            return self.model.buscar_credenciais(system_name)
        except Exception as e:
            logger.error(f"Erro ao buscar: {e}")
            return None

    def save_credentials(self, username, password, system_name):
        if not username or not password:
            self._show_snack("Preencha usuário e senha!")
            return False

        try:
            self.model.salvar_credenciais(username, password, system_name)
            self._show_snack(f"Credenciais do {system_name} prontas!")
            return True
        except Exception as e:
            logger.error(f"Erro ao salvar: {e}")
            return False

    def _show_snack(self, message):
        show_snack(self.page, message)

    def _show_snack_erro(self, message):
        show_error_snack(self.page, message)

    def start_automation(self, number_cib_input, caminho_arquivo_input, system_name):
        credentials = self.load_saved_credentials(system_name)

        if not credentials:
            self._show_snack("Credenciais não encontradas. Salve-as primeiro!")
            return

        if not number_cib_input or not caminho_arquivo_input:
            self._show_snack("Preencha o número da CIB e selecione o arquivo!")
            return

        self._show_snack("Iniciando automação Playwright...")

        automacao_thread = threading.Thread(
            target=self._run_playwright_script,
            args=(
                credentials[0],
                credentials[1],
                number_cib_input,
                caminho_arquivo_input,
            ),
            daemon=True,
        )
        automacao_thread.start()

    def _format_df(self, caminho_arquivo, number_cib):
        df = pd.read_excel(caminho_arquivo).copy()
        return self.format_dataframe(df, number_cib)

    @staticmethod
    def format_dataframe(df, number_cib: str):
        df = df.copy()
        colunas_necessarias = [
            "DATA",
            "MUNICIPIO",
            "COMPETENCIA",
            "Nº NOB",
            "VALOR",
        ]
        faltantes = [col for col in colunas_necessarias if col not in df.columns]
        if faltantes:
            raise ValueError(
                f"A planilha não possui as colunas necessárias: {', '.join(faltantes)}."
            )

        df["DATA"] = pd.to_datetime(df["DATA"], dayfirst=True, errors="raise")

        df["MUNICIPIO"] = df["MUNICIPIO"].astype(str).str.strip()
        for origem, destino in MUNICIPIO_NORMALIZACOES.items():
            df["MUNICIPIO"] = df["MUNICIPIO"].str.replace(origem, destino, regex=False)

        df.loc[:, "DESCRIÇÃO"] = (
            "REPASSE FINANCEIRO AO FUNDO MUNICIPAL DE SAÚDE CONFORME RES CIB/BA Nº "
            + str(number_cib).strip()
            + " COMPETÊNCIA "
            + df["COMPETENCIA"].astype(str)
            + " -  NOB  "
            + df["Nº NOB"].astype(str)
        )
        df.loc[:, "VALOR_STR"] = df["VALOR"].apply(
            lambda x: f"{float(x):.2f}".replace(".", ",")
        )
        df.loc[:, "MUNICIPIO_BUSCA"] = (
            "PREFEITURA MUNICIPAL DE " + df["MUNICIPIO"].str.upper()
        )

        return df

    def _run_playwright_script(self, username, password, number_cib, caminho_arquivo):
        """Executa a rotina de automação no sistema SIGAF."""
        self._show_snack(f"Iniciando automação: {username} | CIB: {number_cib}")
        info_linha = "Preparando dados..."
        try:
            df = self._format_df(caminho_arquivo, number_cib)
            launch_kwargs = {"headless": False, "slow_mo": 500}
            firefox_exe = get_firefox_executable_path()
            if firefox_exe:
                launch_kwargs["executable_path"] = firefox_exe
            with sync_playwright() as p:
                browser = p.firefox.launch(**launch_kwargs)
                page = browser.new_page()
                info_linha = self.open_browser(page, username, password, df)
                browser.close()
                self._show_snack("Automação concluída com sucesso!")
                logger.info("Automação concluída com sucesso!")

        except Exception as e:
            mensagem_completa = f"Erro crítico: {str(e)}\nÚltimo status: {info_linha}"
            logger.error(mensagem_completa)
            self._show_snack_erro(mensagem_completa)

    def open_browser(self, page, username, password, df):
        page.goto("http://sigaf.sesab.ba.gov.br/")
        page.locator("#login").click()
        page.locator("#login").fill(username)
        page.locator('input[name="senha"]').click()
        page.locator('input[name="senha"]').fill(password)
        with page.expect_popup() as page3_info:
            page.get_by_role("button", name="Login de usuário").click()
        page3 = page3_info.value
        try:
            page3.close()
        except Exception:
            pass

        page.goto(
            "http://sigaf.sesab.ba.gov.br/?page=meta/view&id_view=tb_lancamento_1&_menu_acessado=406"
        )
        ultima_linha_processada = "Iniciando iteração no DataFrame"
        total_linhas = len(df)

        for idx, (_, row) in enumerate(df.iterrows(), start=1):
            ultima_linha_processada = f"Linha {idx}/{total_linhas}: {row['MUNICIPIO']}"
            logger.info(ultima_linha_processada)
            try:
                page.wait_for_timeout(1000)
                page.get_by_role("button", name="Adicionar Lançamento").click()

                page.locator(
                    'input[name="dia_dth_lancamento**246,0;201___dta//0/0"]'
                ).fill(row["DATA"].strftime("%d"))
                page.locator(
                    'input[name="mes_dth_lancamento**246,0;201___dta//0/0"]'
                ).fill(row["DATA"].strftime("%m"))
                page.locator(
                    'input[name="ano_dth_lancamento**246,0;201___dta//0/0"]'
                ).fill(row["DATA"].strftime("%Y"))
                page.locator(
                    'input[name="dsc_lancamento**246,0;201___str//0/0"]'
                ).fill(row["DESCRIÇÃO"])
                page.locator(
                    'select[name="cod_lancamento_tipo**246,0;201___int//0/0"]'
                ).select_option("6")
                page.locator(
                    'input[name="vlr_lancamento**246,0;201___rea//0/0"]'
                ).fill(row["VALOR_STR"])
                page.wait_for_timeout(1000)
                logger.info(
                    f"Adicionando lançamento para o município: {row['MUNICIPIO']} | Valor: {row['VALOR_STR']}"
                )
                with page.expect_popup() as page4_info:
                    page.locator(
                        '[id="cod_unidade_saude**246,0;201___nfm//0/0_seleciona"]'
                    ).click()
                page4 = page4_info.value
                page4.get_by_role("textbox").click()
                page4.get_by_role("textbox").fill(row["MUNICIPIO_BUSCA"])
                page4.get_by_role("button", name="Buscar").click()
                page4.locator("#ctr_item_listagem_0").check()
                page4.wait_for_timeout(1000)
                page4.locator("#link_listagem #btn_lista_selecao_selecionar").click()
                page4.get_by_role("button", name="Selecionar").click()
                page4.close()
                try:
                    page.once("dialog", lambda dialog: dialog.dismiss())
                except Exception:
                    pass
                page.wait_for_timeout(1000)
                page.get_by_role("button", name="Adicionar").click()
                logger.info(f"Progresso: {row['MUNICIPIO']} processado.")

            except Exception as error:
                raise Exception(
                    f"Falha ao processar Município '{row['MUNICIPIO']}'. Detalhes: {error}"
                )

        return ultima_linha_processada
