"""Uploaded files between preview and commit, kept in memory only."""

import secrets
import threading
from collections import OrderedDict
from collections.abc import Sequence

from localledger.services.import_service import ImportFile


class PreviewStore:
    """Keeps the files of the most recent previews (never written to disk)."""

    def __init__(self, max_entries: int = 5) -> None:
        self._entries: OrderedDict[str, list[ImportFile]] = OrderedDict()
        self._max_entries = max_entries
        self._lock = threading.Lock()

    def add(self, files: Sequence[ImportFile]) -> str:
        preview_id = secrets.token_urlsafe(16)
        with self._lock:
            self._entries[preview_id] = list(files)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
        return preview_id

    def get(self, preview_id: str) -> list[ImportFile] | None:
        with self._lock:
            return self._entries.get(preview_id)

    def remove(self, preview_id: str) -> None:
        with self._lock:
            self._entries.pop(preview_id, None)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
