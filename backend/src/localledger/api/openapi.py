"""Export the OpenAPI description, used by ``pnpm gen:api`` in the frontend.

Usage: ``uv run python -m localledger.api.openapi <output.json>``
"""

import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy.orm import sessionmaker

from localledger.api.app import create_app


def build_openapi() -> dict[str, Any]:
    # No database is needed to describe the API.
    schema: dict[str, Any] = create_app(sessionmaker(), session_token="unused").openapi()
    return schema


def render_openapi() -> str:
    return json.dumps(build_openapi(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Aufruf: python -m localledger.api.openapi <ausgabe.json>", file=sys.stderr)
        return 2
    Path(args[0]).write_text(render_openapi(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
