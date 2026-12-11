import os
import sys
from pathlib import Path

APP_NAME = "SAFTEC"


def is_packaged() -> bool:
    """Retorna True quando executado como executável empacotado (Flet/Inno Setup)."""
    if getattr(sys, "frozen", False):
        return True
    exe_name = os.path.basename(sys.executable).lower()
    return exe_name not in ("python.exe", "pythonw.exe", "python", "python3")


def is_android() -> bool:
    return sys.platform == "android"


def get_install_dir() -> Path:
    """Retorna a raiz do projeto (dev) ou o diretório do executável (produção)."""
    if is_packaged():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_app_data_dir() -> Path:
    """Retorna o diretório base de dados persistentes do aplicativo."""
    if is_android():
        return Path(os.getcwd()) / "files"
    if is_packaged():
        base = Path(os.getenv("LOCALAPPDATA", Path.home()))
        return base / APP_NAME
    return get_install_dir()


def get_log_dir() -> Path:
    """Retorna o diretório de logs (logs/ em dev, %LOCALAPPDATA%/SAFTEC/logs em produção)."""
    return get_app_data_dir() / "logs"


def get_database_path(relative_path: str = "data/fleting.db") -> Path:
    """Retorna o caminho completo do banco SQLite, criando a pasta pai se necessário."""
    db_path = get_app_data_dir() / Path(relative_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def get_asset_path(filename: str) -> Path:
    """
    Resolve um arquivo dentro de assets/ funcionando tanto em dev
    quanto no executável compilado pelo Flet (flutter_assets ou raiz).
    """
    install_dir = get_install_dir()
    if is_packaged():
        flutter_asset = install_dir / "data" / "flutter_assets" / "assets" / filename
        if flutter_asset.exists():
            return flutter_asset
    return install_dir / "assets" / filename


def configure_playwright_env() -> str:
    """Define PLAYWRIGHT_BROWSERS_PATH apontando para ms-playwright antes do import do Playwright."""
    playwright_path = str(get_install_dir() / "ms-playwright")
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = playwright_path
    return playwright_path


def get_firefox_executable_path() -> str | None:
    """
    Localiza o firefox.exe empacotado em ms-playwright/firefox-*/firefox/firefox.exe.
    Garante resiliência mesmo em pequenas divergências de revisão do Playwright.
    """
    ms_dir = get_install_dir() / "ms-playwright"
    if not ms_dir.is_dir():
        return None
    candidates = sorted(
        ms_dir.glob("firefox-*/firefox/firefox.exe"),
        key=lambda p: p.parent.parent.name,
        reverse=True,
    )
    for exe in candidates:
        if exe.is_file():
            return str(exe)
    return None
