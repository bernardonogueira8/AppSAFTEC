import asyncio
import importlib
import json
import logging
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path

import flet as ft
from packaging import version

from core.paths import APP_NAME, configure_playwright_env
from version import APP_VERSION

__all__ = [
    "APP_NAME",
    "APP_VERSION",
    "Path",
    "async_playwright",
    "asyncio",
    "configure_playwright_env",
    "datetime",
    "ft",
    "httpx",
    "importlib",
    "json",
    "logging",
    "np",
    "os",
    "pd",
    "sqlite3",
    "subprocess",
    "sync_playwright",
    "sys",
    "tempfile",
    "threading",
    "version",
]

# Mantém o ambiente do Playwright configurado sem impor o custo de import no startup
configure_playwright_env()

_LAZY_MODULES = {
    "httpx": ("httpx", None),
    "np": ("numpy", None),
    "pd": ("pandas", None),
    "async_playwright": ("playwright.async_api", "async_playwright"),
    "sync_playwright": ("playwright.sync_api", "sync_playwright"),
}


def __getattr__(name: str):
    """
    Lazy loading de bibliotecas pesadas (pandas, numpy, httpx, playwright)
    preservando 100% de compatibilidade com `from core import ...`.
    """
    if name in _LAZY_MODULES:
        module_name, attr_name = _LAZY_MODULES[name]
        if module_name.startswith("playwright"):
            configure_playwright_env()
        module = importlib.import_module(module_name)
        value = getattr(module, attr_name) if attr_name else module
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
