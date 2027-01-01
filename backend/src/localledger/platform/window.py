"""Native window via pywebview (WebKit on macOS, WebView2 on Windows, WebKitGTK on Linux)."""

import importlib
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from webview import Window

WINDOW_TITLE = "LocalLedger"

_window: "Window | None" = None


def _gui_backend() -> Literal["gtk"] | None:
    # On Linux use the GTK backend (WebKitGTK, ADR 0004); elsewhere the default.
    return "gtk" if sys.platform.startswith("linux") else None


def backend_module() -> str:
    """The pywebview module that draws the window on this OS."""
    if sys.platform == "darwin":
        return "webview.platforms.cocoa"
    if sys.platform == "win32":
        return "webview.platforms.winforms"
    return "webview.platforms.gtk"


def check_backend() -> None:
    """Import the window backend without opening a window (raises if it is missing)."""
    importlib.import_module(backend_module())


def open_window(url: str, debug: bool = False) -> None:
    """Open the app window and block until it is closed."""
    global _window
    import webview  # imported lazily: only needed when a window is shown

    _window = webview.create_window(
        WINDOW_TITLE,
        url,
        width=1280,
        height=820,
        min_size=(900, 600),
        text_select=True,
    )
    try:
        webview.start(gui=_gui_backend(), debug=debug, private_mode=True)
    finally:
        _window = None


def ask_save_path(suggested_name: str) -> Path | None:
    """Native "save as" dialog of the open window (callable from any thread).

    Returns ``None`` if the user cancels or no window is open.
    """
    import webview

    window = _window
    if window is None:
        return None
    result = window.create_file_dialog(
        webview.FileDialog.SAVE,
        directory=str(Path.home()),
        save_filename=suggested_name,
    )
    if not result:
        return None
    # pywebview returns a string on some platforms and a sequence on others.
    chosen = result if isinstance(result, str) else result[0]
    return Path(chosen)
