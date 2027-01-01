# 0003 – Local data storage with SQLite

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Patrick

## Context

Account transactions are sensitive data. The app is intended for one person on one computer. The amount of data is small (a few thousand transactions per year). Filters, totals by category and period, and reliable transactions during import are required.

## Decision

All data is stored **locally in an SQLite file**, in the operating system's user data directory (determined via `platformdirs`: macOS `~/Library/Application Support/Finanzplaner/`, Windows `%LOCALAPPDATA%\Finanzplaner\`, Linux `~/.local/share/finanzplaner/`). Schema changes are made exclusively via Alembic migrations. There is no cloud connection and no outbound network access. Backups are made by exporting the database file from the app.

## Alternatives considered

- **CSV/JSON files** – simple, but no queries, transactions or integrity rules.
- **DuckDB** – very strong for analyses, but less common for many small writes (changing a category); can be used additionally for reports later if needed.
- **PostgreSQL/server database** – unnecessary operating effort for a local single-user app.
- **Cloud storage** – contradicts the goal of keeping data local.

## Consequences

- Positive: No installation needed, one file, simple backup, included in Python.
- Negative: No built-in encryption; the file is as protected as the user account or the disk encryption (FileVault). Encryption (e.g. SQLCipher) can be added later through a new ADR.
- Simultaneous access from several devices is not supported.
- The schema supports multiple accounts (all transactions belong to an `account`), even though the MVP uses only one account.
