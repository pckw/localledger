# AGENTS.md

Notes for coding agents (and humans) working on this repository.

## Project overview

LocalLedger is a local desktop app for keeping track of your own finances.
MVP: CSV import of bank transactions, categorization (manual + rules), reports by category.

- Target platforms: **macOS, Windows and Linux** (see ADR 0006).
- The data model supports multiple accounts, but the MVP user interface supports **exactly one account**.
- **Pending transactions are ignored** (not imported).

- Functional concept: [`docs/concept.md`](docs/concept.md)
- Architecture decisions: [`docs/adr/`](docs/adr/) – read before larger changes
- Languages: documentation, ADRs and commits in **English**, UI texts in **German**. Code (identifiers, comments in code) in **English**.

> Status: concept phase. The structure and commands described below apply from work package AP0 (project setup) onwards. If some of it does not exist yet, do not silently set it up differently; follow the concept.

## Architecture in brief

- **Backend**: Python ≥ 3.12, FastAPI, SQLAlchemy 2 + Alembic, SQLite (ADR 0002, 0003)
- **Frontend**: React + TypeScript (Vite), in the desktop window via pywebview (ADR 0004)
- **Amounts**: integers in cents (ADR 0005)
- One process: `__main__` starts FastAPI on `127.0.0.1` (random port, session token) and opens the window.
- Backend layers (dependencies only from top to bottom):
  `api/` → `services/` → `domain/` and `db/`; `importers/` produce plain domain objects.
  `domain/` has **no** I/O or framework dependencies.

## Structure

```
backend/src/localledger/
  domain/       entities, Money, normalization, rule engine (pure, easy to test)
  importers/    one module per bank format; BankImporter interface (detect, parse)
  services/     import, categorization, reports
  db/           SQLAlchemy models, repositories; migrations in backend/alembic/
  api/          FastAPI routers and Pydantic schemas (thin, no business logic)
  platform/     small OS-specific details (paths, window backend), nothing else
backend/tests/  unit/, integration/, fixtures/ (anonymized CSVs only)
frontend/src/   api/ (generated types), features/<area>/, components/, app/
docs/           concept.md, adr/
data/           real bank exports – do NOT version
```

## Commands

Backend (in the `backend/` folder):

```bash
uv sync                          # install dependencies
uv run pytest                    # tests
uv run ruff check . && uv run ruff format --check .
uv run mypy src
uv run alembic upgrade head      # apply migrations
uv run alembic revision --autogenerate -m "<description>"
uv run localledger              # start the app (window)
uv run localledger --dev        # backend without a window, for the Vite dev server
uv run localledger --serve      # server on the home network (run --set-password first), see docs/raspberry-pi.md
```

Frontend (in the `frontend/` folder):

```bash
pnpm install
pnpm dev                         # Vite dev server (against a running backend in --dev mode)
pnpm test                        # Vitest
pnpm lint && pnpm typecheck
pnpm build                       # output is served by the backend
pnpm gen:api                     # generate TS types from the OpenAPI description
```

Before finishing a change: run the tests, linting and type checks of the affected part.

## Conventions

### Money and dates
- Amounts are **always integers in cents** (`amount_cents`). Never `float`. Parse via `Decimal`.
- Negative = expense, positive = income.
- Dates as `datetime.date`, in the DB as ISO dates. Displayed in German format in the frontend (`Intl`).

### CSV import
- Read files with `utf-8-sig` (BOM). Separator `;`. German number format (`1.234,56`).
- Search for the header row, do not address it by fixed line numbers; trim column names (`"Buchung "`).
- `n/a` and masked values (`XXXX`) → `None`.
- Pending transactions (`Valuta = vorgemerkt`) are skipped during parsing and only counted in the import preview.
- New bank format = new module in `importers/` + fixture + tests. Services and UI remain unchanged.
- Duplicate detection via fingerprint + occurrence (see concept 5.3). Changes to it need tests for overlapping imports and identical transactions on the same day.

### Categorization
- Manually set categories (`category_source = manual`) are **never** overwritten by rules.
- The rule engine remains a pure function in `domain/`.

### Platform independence (macOS, Windows, Linux)
- Paths only via `pathlib` and `platformdirs`, never hard-coded (`~/Library/…`, `C:\…`) or joined with `/`.
- Always open files with an explicit encoding (`encoding="utf-8-sig"` or `"utf-8"`), never use the system default (Windows!).
- No shell calls and no OS-specific libraries in the backend; if unavoidable, encapsulate them behind a function in `platform/`.
- Take file names with umlauts into account (e.g. `Umsatzübersicht_….csv`).
- Do not test the frontend in Chromium only: the window uses the system WebView (WebKit, WebView2, WebKitGTK).
- CI runs the backend tests on all three operating systems.

### Database
- Every schema change goes through an Alembic migration. Do not change existing migrations afterwards.
- Imports run in a single DB transaction.

### Code style
- Python: ruff (lint + format), type annotations everywhere, mypy strict for `domain/` and `services/`.
- TypeScript: `strict`, no `any`. Server state via TanStack Query, no custom fetch logic in components.
- Small, focused changes; tests in the same commit as the code.
- Commit messages in English, imperative mood, e.g. "Importer: parse thousands separator in amounts".

## Privacy and security

- **Do not commit real account data.** `data/` is for local exports and is listed in `.gitignore`. Test fixtures must be anonymized (names, account numbers, IBANs replaced).
- No outbound network access, no telemetry, no cloud services.
- The API binds only to `127.0.0.1` and requires the session token. The only exception is server mode `--serve` (ADR 0013): IPv4 on the home network, only with password login.
- Do not write contents of bank exports to logs at a level above DEBUG.

## Architecture decisions (ADR)

- Record decisions that affect structure, technology, data format or dependencies as an ADR in `docs/adr/`.
- Template: `docs/adr/0000-template.md`. Consecutive number, file name `NNNN-short-title.md`, add an entry to `docs/adr/README.md`.
- Accepted ADRs are not rewritten; a new decision replaces them ("Superseded by ADR NNNN").
- If a planned change contradicts an accepted ADR: do not just implement it, propose a new ADR first.

## What agents should not do

- No new runtime dependencies without justification (for larger ones: ADR).
- Do not read or change files in `data/`, or use them in tests.
- Do not delete or rewrite migrations, do not commit database files.
- Do not commit or push unless the task explicitly calls for it.
