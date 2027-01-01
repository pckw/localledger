"""Text normalization for rules, search and fingerprints (concept 5.3, 6.2)."""

import re

_WHITESPACE = re.compile(r"\s+")


def normalize_text(value: str | None) -> str:
    """Trim, lower-case and collapse runs of whitespace into one space."""
    if not value:
        return ""
    return _WHITESPACE.sub(" ", value).strip().lower()
