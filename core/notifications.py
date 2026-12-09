import asyncio

import flet as ft


def _schedule_update(page: ft.Page, loop: asyncio.AbstractEventLoop | None = None):
    """Atualiza a página de forma segura tanto na thread principal quanto em threads secundárias."""
    if loop and loop.is_running():
        async def _refresh():
            try:
                page.update()
            except Exception:
                pass

        asyncio.run_coroutine_threadsafe(_refresh(), loop)
        return

    try:
        page.update()
    except Exception:
        pass


def show_snack(
    page: ft.Page,
    message: str,
    *,
    duration: int = 4000,
    action: str | None = None,
    loop: asyncio.AbstractEventLoop | None = None,
):
    """Exibe um SnackBar limpando instâncias anteriores já fechadas para evitar vazamento no overlay."""
    if page is None:
        return

    # Remove SnackBars antigos para evitar crescimento infinito de page.overlay
    page.overlay[:] = [ctrl for ctrl in page.overlay if not isinstance(ctrl, ft.SnackBar)]

    snack = ft.SnackBar(
        content=ft.Text(message),
        duration=duration,
        open=True,
    )

    if action:
        def _close(_):
            snack.open = False
            _schedule_update(page, loop)

        snack.action = action
        snack.on_action = _close

    page.overlay.append(snack)
    _schedule_update(page, loop)


def show_error_snack(
    page: ft.Page,
    message: str,
    loop: asyncio.AbstractEventLoop | None = None,
):
    """Exibe um SnackBar persistente de erro que fecha no clique em 'Fechar'."""
    show_snack(
        page,
        message,
        duration=3600000,
        action="Fechar",
        loop=loop,
    )
