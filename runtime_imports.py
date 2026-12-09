"""
Imports estáticos obrigatórios para garantir que o empacotador do Flet
(`flet build windows`) inclua todas as views carregadas dinamicamente por `configs/routes.py`.
"""

from views.pages.emailceaf_view import EmailceafView
from views.pages.exit_view import ExitView
from views.pages.home_view import HomeView
from views.pages.plan_ceaf_view import Plan_ceafView
from views.pages.sei_caj_view import Sei_cajView
from views.pages.sei_dma_view import Sei_dmaView
from views.pages.sigaf_contrapartida_view import Sigaf_contrapartidaView
from views.pages.simpas_entradas_saidas_view import Simpas_entradas_saidasView
from views.pages.simpas_estoque_view import Simpas_estoqueView
from views.pages.update_view import UpdateView

__all__ = [
    "EmailceafView",
    "ExitView",
    "HomeView",
    "Plan_ceafView",
    "Sei_cajView",
    "Sei_dmaView",
    "Sigaf_contrapartidaView",
    "Simpas_entradas_saidasView",
    "Simpas_estoqueView",
    "UpdateView",
]
