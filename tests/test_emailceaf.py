import pandas as pd
import pytest
from openpyxl import load_workbook

from controllers.emailceaf_controller import (
    COL_AVALIADA,
    COL_BI,
    COL_EMAILS,
    EmailceafController,
    normalize_text,
    parse_emails,
    render_template_text,
    strip_excel_ext,
)


def _create_control_excel(path, rows):
    df = pd.DataFrame(rows, columns=[COL_BI, COL_AVALIADA, COL_EMAILS])
    df.to_excel(path, index=False)


def test_text_helpers_and_email_parsing():
    assert normalize_text("  BRS CÍCERO DANTAS ") == "brs cicero dantas"
    assert normalize_text("FAMAR – Farmácia") == "famar - farmacia"
    assert strip_excel_ext("10ª DIRETORIA - PAULO AFONSO.xlsx") == "10ª DIRETORIA - PAULO AFONSO"
    assert parse_emails("a@saude.ba.gov.br, b@saude.ba.gov.br; A@saude.ba.gov.br, invalido") == [
        "a@saude.ba.gov.br",
        "b@saude.ba.gov.br",
    ]
    assert parse_emails(None) == []
    assert render_template_text("Prog {unidade} {nao_quebra}", "BRS JEQUIÉ") == (
        "Prog BRS JEQUIÉ {nao_quebra}"
    )


def test_regular_mode_matches_exact_evaluated_and_prefix_bi(tmp_path):
    control = tmp_path / "controle.xlsx"
    pasta_unidade = tmp_path / "unidade"
    pasta_bi = tmp_path / "bi"
    pasta_unidade.mkdir()
    pasta_bi.mkdir()

    _create_control_excel(
        control,
        [
            (
                "10ª DIRETORIA REGIONAL DE SAUDE - PAULO AFONSO.xlsx",
                "BRS PAULO AFONSO ",
                "u1@saude.ba.gov.br, equipe@saude.ba.gov.br",
            ),
            (
                "11ª DIRETORIA REGIONAL DE SAUDE - CICERO DANTAS.xlsx",
                "BRS CÍCERO DANTAS ",
                "u2@saude.ba.gov.br",
            ),
            (
                "HOSPITAL ANA NERY - HAN.xlsx",
                None,
                "han@saude.ba.gov.br",
            ),
            (
                "CREASI.xlsx",
                "CREASI ",
                "creasi@saude.ba.gov.br",
            ),
        ],
    )

    # Pasta unidade: match pelo começo do nome + temporário ~$ ignorado
    (pasta_unidade / "BRS PAULO AFONSO - Avaliacao Dez2026.xlsx").write_bytes(b"ok")
    (pasta_unidade / "~$BRS PAULO AFONSO.xlsx").write_bytes(b"temp")
    (pasta_unidade / "BRS CICERO DANTAS_2026.xlsx").write_bytes(b"ok")
    (pasta_unidade / "CREASI.xlsx").write_bytes(b"ok")

    # Pasta BI: arquivo começa com o texto da coluna BI (com sufixo extra!)
    (pasta_bi / "10ª DIRETORIA REGIONAL DE SAUDE - PAULO AFONSO - Dez2026.xlsx").write_bytes(b"bi")
    (pasta_bi / "HOSPITAL ANA NERY - HAN - Dez2026.xlsx").write_bytes(b"bi_han")
    # Ambiguidade no BI para CREASI (2 arquivos com mesmo prefixo -> pula por segurança)
    (pasta_bi / "CREASI_Nov.xlsx").write_bytes(b"bi1")
    (pasta_bi / "CREASI_Dez.xlsx").write_bytes(b"bi2")

    items = EmailceafController.build_dispatch_plan(
        control_file=str(control),
        pasta_unidade=str(pasta_unidade),
        tipo_programacao="regular",
        pasta_bi=str(pasta_bi),
    )

    assert len(items) == 4

    # 1) Paulo Afonso: ambos encontrados por prefixo -> PRONTO com 2 anexos
    assert items[0].pronto is True
    assert items[0].unidade == "BRS PAULO AFONSO"
    assert len(items[0].anexos) == 2
    assert items[0].anexos[0].name == "BRS PAULO AFONSO - Avaliacao Dez2026.xlsx"
    assert items[0].anexos[1].name == "10ª DIRETORIA REGIONAL DE SAUDE - PAULO AFONSO - Dez2026.xlsx"

    # 2) Cícero Dantas: faltou BI -> PULADO na programação regular
    assert items[1].pronto is False
    assert "BI" in items[1].motivo

    # 3) HAN: sem Planilha Avaliada, mas existe planilha BI -> PRONTO com 1 anexo e {unidade} da coluna BI
    assert items[2].pronto is True
    assert items[2].unidade == "HOSPITAL ANA NERY - HAN"
    assert len(items[2].anexos) == 1
    assert items[2].anexos[0].name == "HOSPITAL ANA NERY - HAN - Dez2026.xlsx"
    assert "Apenas planilha BI" in items[2].motivo

    # 4) CREASI: múltiplos arquivos BI com mesmo prefixo -> PULADO com aviso
    assert items[3].pronto is False
    assert "Múltiplos arquivos" in items[3].motivo


def test_regular_mode_only_bi_uses_bi_column_even_when_avaliada_name_exists(tmp_path):
    control = tmp_path / "controle.xlsx"
    pasta_unidade = tmp_path / "unidade"
    pasta_bi = tmp_path / "bi"
    pasta_unidade.mkdir()
    pasta_bi.mkdir()

    _create_control_excel(
        control,
        [
            (
                "12ª DIRETORIA REGIONAL DE SAUDE - SERRINHA.xlsx",
                "BRS SERRINHA ",
                "serrinha@saude.ba.gov.br",
            ),
        ],
    )
    # Sem arquivo na pasta unidade, apenas na pasta BI
    (pasta_bi / "12ª DIRETORIA REGIONAL DE SAUDE - SERRINHA_2026.xlsx").write_bytes(b"bi")

    items = EmailceafController.build_dispatch_plan(
        control_file=str(control),
        pasta_unidade=str(pasta_unidade),
        tipo_programacao="regular",
        pasta_bi=str(pasta_bi),
    )

    assert len(items) == 1
    assert items[0].pronto is True
    assert items[0].unidade == "12ª DIRETORIA REGIONAL DE SAUDE - SERRINHA"
    assert len(items[0].anexos) == 1
    assert items[0].anexos[0].name == "12ª DIRETORIA REGIONAL DE SAUDE - SERRINHA_2026.xlsx"


def test_complementar_mode_requires_only_pasta_unidade(tmp_path):
    control = tmp_path / "controle.xlsx"
    pasta_unidade = tmp_path / "unidade"
    pasta_unidade.mkdir()

    _create_control_excel(
        control,
        [
            ("10ª DIRETORIA.xlsx", "BRS PAULO AFONSO ", "u1@saude.ba.gov.br"),
            ("12ª DIRETORIA.xlsx", "BRS SERRINHA ", "u2@saude.ba.gov.br"),
        ],
    )
    (pasta_unidade / "BRS PAULO AFONSO_COMPLEMENTAR.xlsx").write_bytes(b"ok")

    items = EmailceafController.build_dispatch_plan(
        control_file=str(control),
        pasta_unidade=str(pasta_unidade),
        tipo_programacao="complementar",
    )

    assert items[0].pronto is True
    assert len(items[0].anexos) == 1
    assert items[0].anexos[0].name == "BRS PAULO AFONSO_COMPLEMENTAR.xlsx"

    assert items[1].pronto is False
    assert "não encontrada" in items[1].motivo


def test_missing_required_columns_raises(tmp_path):
    control = tmp_path / "invalida.xlsx"
    pd.DataFrame({"OutraCol": ["x"]}).to_excel(control, index=False)
    pasta = tmp_path / "p1"
    pasta.mkdir()

    with pytest.raises(ValueError, match="colunas obrigatórias"):
        EmailceafController.build_dispatch_plan(
            control_file=str(control),
            pasta_unidade=str(pasta),
            tipo_programacao="complementar",
        )


def test_write_report_xlsx_generates_formatted_workbook_and_is_ignored_in_next_run(tmp_path):
    control = tmp_path / "controle.xlsx"
    pasta_unidade = tmp_path / "unidade"
    pasta_unidade.mkdir()

    _create_control_excel(
        control,
        [("10ª DIRETORIA.xlsx", "BRS PAULO AFONSO ", "u1@saude.ba.gov.br")],
    )
    (pasta_unidade / "BRS PAULO AFONSO.xlsx").write_bytes(b"ok")

    items = EmailceafController.build_dispatch_plan(
        control_file=str(control),
        pasta_unidade=str(pasta_unidade),
        tipo_programacao="complementar",
    )
    items[0].status = "ENVIADO"
    report = EmailceafController.write_report_xlsx(str(pasta_unidade), items)

    assert report.exists()
    assert report.suffix == ".xlsx"

    wb = load_workbook(report)
    ws = wb["Relatorio_Envio"]
    headers = [ws.cell(row=1, column=c).value for c in range(1, 7)]
    assert headers == ["Unidade", "Emails", "Status", "Anexos", "Detalhes", "Horario"]
    assert ws.cell(row=2, column=1).value == "BRS PAULO AFONSO"
    assert ws.cell(row=2, column=3).value == "ENVIADO"

    # Garante que relatórios anteriores salvos na pasta não atrapalham execuções futuras
    items_next = EmailceafController.build_dispatch_plan(
        control_file=str(control),
        pasta_unidade=str(pasta_unidade),
        tipo_programacao="complementar",
    )
    assert items_next[0].pronto is True
    assert items_next[0].anexos[0].name == "BRS PAULO AFONSO.xlsx"


def test_status_do_envio_filters_enviar_and_nao_enviar(tmp_path):
    control = tmp_path / "controle_status.xlsx"
    pasta_unidade = tmp_path / "unidade"
    pasta_unidade.mkdir()

    df = pd.DataFrame(
        [
            ("10ª DIR.xlsx", "BRS PAULO AFONSO ", "a@saude.ba.gov.br", "Enviar"),
            ("11ª DIR.xlsx", "BRS CÍCERO DANTAS ", "b@saude.ba.gov.br", "Não enviar"),
            ("12ª DIR.xlsx", "BRS SERRINHA ", "c@saude.ba.gov.br", "  enviar  "),
            ("13ª DIR.xlsx", "BRS JEQUIÉ ", "d@saude.ba.gov.br", None),
            ("14ª DIR.xlsx", "BRS ITAPETINGA ", "e@saude.ba.gov.br", "Já enviado"),
        ],
        columns=[COL_BI, COL_AVALIADA, COL_EMAILS, "Status do Envio"],
    )
    df.to_excel(control, index=False)

    for nome in (
        "BRS PAULO AFONSO.xlsx",
        "BRS CICERO DANTAS.xlsx",
        "BRS SERRINHA.xlsx",
        "BRS JEQUIE.xlsx",
        "BRS ITAPETINGA.xlsx",
    ):
        (pasta_unidade / nome).write_bytes(b"ok")

    items = EmailceafController.build_dispatch_plan(
        control_file=str(control),
        pasta_unidade=str(pasta_unidade),
        tipo_programacao="complementar",
    )

    assert len(items) == 5
    # 1) Enviar -> PRONTO
    assert items[0].pronto is True
    # 2) Não enviar -> PULADO
    assert items[1].pronto is False
    assert "Não enviar" in items[1].motivo
    # 3) "  enviar  " -> PRONTO
    assert items[2].pronto is True
    # 4) Vazio -> PULADO por segurança
    assert items[3].pronto is False
    assert "vazio" in items[3].motivo.lower()
    # 5) Outro texto ("Já enviado") -> PULADO por segurança
    assert items[4].pronto is False
    assert "Já enviado" in items[4].motivo
