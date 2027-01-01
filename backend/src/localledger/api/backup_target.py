"""Where backups go: chosen in a native dialog, a fixed folder or a browser download."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

#: Asks the user for a file name; returns ``None`` if cancelled.
SaveDialog = Callable[[str], Path | None]


@dataclass(frozen=True)
class BackupTarget:
    #: Folder for safety copies, and for backups when there is no dialog (dev mode).
    folder: Path
    save_dialog: SaveDialog | None = None
    #: Server mode: the browser runs on another device and downloads the backup (ADR 0013).
    download: bool = False

    def choose_path(self, suggested_name: str) -> Path | None:
        if self.save_dialog is None:
            return self.folder / suggested_name
        return self.save_dialog(suggested_name)
