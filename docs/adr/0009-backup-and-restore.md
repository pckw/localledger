# 0009 – Backup and restore of the database

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Patrick

## Context

ADR 0003 specifies that backups are made by exporting the database file from the app. It was still open how the file is created while the app is running, where it is saved, and how to restore a backup without losing data.

## Decision

- **Format:** A backup is a complete SQLite file (`finanzplaner-backup-YYYY-MM-DD-HHMMSS.sqlite`). It is created with SQLite itself (serialization over the running connection), not by copying the file. It is therefore consistent even while the app is running.
- **Location:** In the app, it is chosen in pywebview's native "Save as" dialog. In development mode without a window, the file ends up in the `Sicherungen` folder in the data directory.
- **Restoring replaces all data.** There is no merging. The app asks for confirmation first.
- **Safety copy:** Before every restore, the app saves the current data as `vor-wiederherstellung-….sqlite` in the `Sicherungen` folder. This makes it possible to undo a mistake.
- **Checks before replacing:** SQLite signature, `PRAGMA integrity_check`, the required tables and a known Alembic revision. Backups from a newer app version are rejected. Older backups are migrated to the current state after being restored.
- Restoring uses SQLite's backup API into the existing database. The file is therefore not swapped while connections are open (important on Windows).

## Alternatives considered

- **Having users copy the file in Explorer/Finder:** simple, but not reliably consistent while the app is running and hard to find for non-experts.
- **Export as CSV or JSON:** readable, but rules, assignments and import history would have to be mapped individually. The raw data of the transactions is in the database anyway.
- **Download via the WebView's browser download:** differs by operating system in pywebview and is switched off by default. The native dialog is more reliable.

## Consequences

- Positive: One file contains everything. It can be opened with any SQLite tool, and backups from older versions remain usable.
- Positive: An accidental restore is reversible.
- Negative: The backup is not encrypted. It contains the same account data as the app and must be stored accordingly.
- Negative: Safety copies accumulate in the `Sicherungen` folder and are not deleted automatically.
