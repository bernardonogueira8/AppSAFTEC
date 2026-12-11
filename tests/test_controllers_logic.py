import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from controllers.plan_ceaf_controller import PlanCeafController, sanitize_filename
from controllers.sei_dma_controller import (
    SeiDmaController,
    extract_redmine_issue_id,
    extract_sei_number_from_text,
)
from controllers.sigaf_contrapartida_controller import SigafContrapartidaController
from controllers.update_controller import UpdateController


def test_sigaf_format_dataframe_handles_day_gt_12_and_normalizes_municipios():
    df = pd.DataFrame(
        {
            "DATA": ["25/03/2026", "05/11/2026"],
            "MUNICIPIO": ["MARAGOJIPE", "CABACEIRA DO PARAGUACU"],
            "COMPETENCIA": ["03/2026", "11/2026"],
            "Nº NOB": ["1234", "5678"],
            "VALOR": [1500.5, 200],
        }
    )

    result = SigafContrapartidaController.format_dataframe(df, "485/2025")

    assert result["DATA"].iloc[0].strftime("%d/%m/%Y") == "25/03/2026"
    assert result["DATA"].iloc[1].strftime("%d/%m/%Y") == "05/11/2026"
    assert result["MUNICIPIO"].iloc[0] == "MARAGOGIPE"
    assert result["MUNICIPIO"].iloc[1] == "CABACEIRAS DO PARAGUAÇU"
    assert result["MUNICIPIO_BUSCA"].iloc[0] == "PREFEITURA MUNICIPAL DE MARAGOGIPE"
    assert result["VALOR_STR"].tolist() == ["1500,50", "200,00"]
    assert "RES CIB/BA Nº 485/2025" in result["DESCRIÇÃO"].iloc[0]


def test_sigaf_format_dataframe_missing_columns_raises():
    df = pd.DataFrame({"DATA": ["25/03/2026"]})
    with pytest.raises(ValueError, match="colunas necessárias"):
        SigafContrapartidaController.format_dataframe(df, "485/2025")


def test_plan_ceaf_splits_by_unidade_with_valid_ooxml_formulas(tmp_path):
    src = tmp_path / "avaliacao.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "CEAF"
    ws.append(["TÍTULO GERAL", "", "", "", "", "BLOCO 2", ""])
    ws.append(["ITEM", "UNIDADE", "MED", "C4", "C5", "QTD", "OBS"])
    ws.append([1, "HOSPITAL A/1", "MED X", "a", "b", 10, "ok"])
    ws.append([2, "HOSPITAL B", "MED Y", "c", "d", 20, ""])
    wb.save(src)

    controller = PlanCeafController()
    done_dirs = []
    errors = []
    controller.on_done = done_dirs.append
    controller.on_error = errors.append
    controller.set_file_path(str(src))
    controller.process()

    assert not errors
    assert len(done_dirs) == 1

    out_a = tmp_path / "avaliacao" / f"{sanitize_filename('HOSPITAL A/1')}.xlsx"
    assert out_a.exists()

    out_wb = load_workbook(out_a)
    out_ws = out_wb["CEAF"]
    formula_f = out_ws.cell(row=out_ws.max_row, column=6).value
    formula_last = out_ws.cell(row=out_ws.max_row, column=out_ws.max_column).value
    # OOXML exige vírgula e nunca ponto e vírgula
    assert formula_f == "=SUBTOTAL(9,F3:F3)"
    assert ";" not in formula_f
    assert ";" not in formula_last


def test_plan_ceaf_missing_unidade_reports_error(tmp_path):
    src = tmp_path / "sem_unidade.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["HEADER"])
    ws.append(["OUTRA_COLUNA"])
    ws.append(["valor"])
    wb.save(src)

    controller = PlanCeafController()
    errors = []
    controller.on_error = errors.append
    controller.set_file_path(str(src))
    controller.process()

    assert len(errors) == 1
    assert "UNIDADE" in errors[0]


def test_sei_dma_formatar_para_sei():
    controller = SeiDmaController(page=None, model=object())
    html = controller.formatar_para_sei("    Linha 1\n\nLinha 2")
    assert "&nbsp;&nbsp;&nbsp;&nbsp;Linha 1" in html
    assert "<br/>" in html
    assert "Linha 2" in html
    assert controller.formatar_para_sei("") == ""


def test_extract_sei_number_and_redmine_issue_id():
    html_snippet = (
        '<a id="anchor165686124" class="infraArvoreNo">'
        '<span id="span165686124" class="infraArvoreNoSelecionado">'
        "019.5165.2026.0219296-29</span></a>"
    )
    assert extract_sei_number_from_text(html_snippet) == "019.5165.2026.0219296-29"
    assert (
        extract_sei_number_from_text('link "019.5165.2026.0195608-00"')
        == "019.5165.2026.0195608-00"
    )
    assert extract_sei_number_from_text("sem numero aqui") is None

    assert (
        extract_redmine_issue_id("https://redmine.saude.ba.gov.br/issues/45812")
        == "45812"
    )
    assert (
        extract_redmine_issue_id(
            "https://redmine.saude.ba.gov.br/projects/afsesab-time-ageis/issues/new"
        )
        is None
    )


def test_update_controller_needs_update():
    assert UpdateController.needs_update({"version": "99.0.0"}) is True
    assert UpdateController.needs_update({"version": "0.0.1"}) is False
