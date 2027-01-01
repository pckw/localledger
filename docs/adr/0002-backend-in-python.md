# 0002 – Backend in Python

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Patrick

## Context

The backend handles CSV import, duplicate detection, categorization and reports. It needs good tools for data processing, dates/decimal numbers and tests. Patrick wants to implement the backend in Python.

## Decision

The backend is written in **Python (≥ 3.12)**. Tools:

- **uv** for dependencies, virtual environment and scripts
- **FastAPI** + **Pydantic** as the local HTTP/JSON API for the frontend
- **SQLAlchemy 2** and **Alembic** for database access and migrations
- **pytest**, **ruff**, **mypy** for quality assurance

Business logic lives in `domain/` and `services/` and is independent of FastAPI and the frontend.

## Alternatives considered

- **TypeScript/Node in the same stack as the frontend** – one language fewer, but not wanted; Python is more convenient for data processing.
- **Rust (e.g. with Tauri)** – fast and compact, but higher development effort for a private project.

## Consequences

- Positive: Familiar language, rich ecosystem (Decimal, csv, possibly pandas for analyses later).
- Negative: Distribution as a desktop app requires bundling a Python interpreter (PyInstaller); see ADR 0004.
- The API is an internal interface between frontend and backend, not a public API.
