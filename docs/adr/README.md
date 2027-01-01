# Architecture decisions (ADR)

Architecture decisions are recorded here as short Markdown documents (format after Michael Nygard, slightly adapted).

## Process

1. Copy `0000-template.md` and assign the next free number: `NNNN-short-title.md`.
2. Set the status to "Proposed", fill it in, get agreement.
3. After the decision, set the status to "Accepted" (or "Rejected") and add it to the list below.
4. Do not change the content of accepted ADRs. If the decision changes, write a new ADR and set the old one to "Superseded by NNNN".

## Overview

| No. | Title | Status | Date |
|---|---|---|---|
| [0001](0001-use-adrs.md) | Record architecture decisions as ADRs | Accepted | 2026-12-19 |
| [0002](0002-backend-in-python.md) | Backend in Python | Accepted | 2026-12-19 |
| [0003](0003-local-data-storage-with-sqlite.md) | Local data storage with SQLite | Accepted | 2026-12-19 |
| [0004](0004-desktop-shell-pywebview-and-react.md) | Desktop shell with pywebview and React frontend | Accepted | 2026-12-19 |
| [0005](0005-amounts-as-integer-cents.md) | Monetary amounts as integers in cents | Accepted | 2026-12-19 |
| [0006](0006-platform-independence.md) | Support for macOS, Windows and Linux | Accepted | 2026-12-19 |
| [0007](0007-frontend-tools-and-libraries.md) | Frontend tools and libraries | Accepted | 2026-12-19 |
| [0008](0008-session-token-via-index-html.md) | Passing the session token via the served index.html | Accepted | 2026-12-19 |
| [0009](0009-backup-and-restore.md) | Backup and restore of the database | Accepted | 2026-12-20 |
| [0010](0010-distribution-with-pyinstaller.md) | Distribution with PyInstaller as a folder build | Accepted | 2026-12-20 |
| [0011](0011-remember-deleted-transactions.md) | Remember deleted transactions by their duplicate key | Accepted | 2026-12-20 |
| [0012](0012-finanzblick-import.md) | Import from Finanzblick with category mapping | Accepted | 2026-12-22 |
| [0013](0013-server-mode-on-home-network.md) | Server mode on the home network with a password | Accepted | 2026-12-28 |
| [0014](0014-split-transactions.md) | Split transactions as separate transactions referencing the original | Accepted | 2026-12-31 |
| [0015](0015-rename-to-localledger.md) | Rename the app to LocalLedger | Proposed | 2027-01-01 |
