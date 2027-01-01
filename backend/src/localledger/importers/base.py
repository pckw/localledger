"""Interface every bank format importer implements (concept 5.2)."""

from typing import Protocol

from localledger.domain.statement import ParsedStatement


class ImportFormatError(ValueError):
    """The file cannot be imported as a whole (unknown or broken format)."""


class BankImporter(Protocol):
    format_id: str
    #: Human-readable description of what the importer expects, for error messages.
    description: str

    def detect(self, text: str) -> bool:
        """Return True if this importer understands ``text``."""
        ...

    def parse(self, text: str) -> ParsedStatement:
        """Parse ``text``; raise ``ImportFormatError`` if it is unusable as a whole.

        Single broken data rows are reported in ``ParsedStatement.errors``.
        """
        ...
