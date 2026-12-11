import json
import re
from pathlib import Path

import runtime_imports
from configs.routes import ROUTES, load_view
from core.paths import get_asset_path
from version import APP_VERSION

ROOT = Path(__file__).resolve().parent.parent


def test_all_routes_load_and_are_in_runtime_imports():
    for route in ROUTES:
        view_cls = load_view(route["view"])
        assert view_cls is not None, f"Falha ao carregar view {route['view']}"
        class_name = route["view"].rsplit(".", 1)[1]
        assert hasattr(
            runtime_imports, class_name
        ), f"View {class_name} ausente em runtime_imports.py (quebra no flet build!)"


def test_all_route_labels_exist_in_pt_and_en():
    pt = json.loads((ROOT / "configs" / "languages" / "pt.json").read_text(encoding="utf-8"))
    en = json.loads((ROOT / "configs" / "languages" / "en.json").read_text(encoding="utf-8"))

    for route in ROUTES:
        parts = route["label"].split(".")
        for lang_name, data in (("pt", pt), ("en", en)):
            node = data
            for part in parts:
                assert part in node, f"Chave '{route['label']}' ausente em {lang_name}.json"
                node = node[part]


def test_versions_are_synchronized():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    iss = (ROOT / "InnoSetup" / "installer.iss").read_text(encoding="utf-8")

    m_pyproject = re.search(r'(?m)^version\s*=\s*"([^"]+)"', pyproject)
    m_iss = re.search(r"(?m)^AppVersion=(.+)$", iss)

    assert m_pyproject and m_pyproject.group(1) == APP_VERSION
    assert m_iss and m_iss.group(1).strip() == APP_VERSION


def test_templates_json_asset_is_valid():
    templates_path = get_asset_path("templates.json")
    assert templates_path.exists()
    data = json.loads(templates_path.read_text(encoding="utf-8"))
    assert isinstance(data, dict) and len(data) > 0


def test_playwright_is_pinned_exact_version_in_pyproject():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(
        r'"playwright==\d+\.\d+\.\d+"', pyproject
    ), "Playwright deve estar fixado com '==' no pyproject.toml para casar com ms-playwright no flet build!"
