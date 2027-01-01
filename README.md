# LocalLedger

Local desktop app for keeping track of your own finances: CSV import of bank transactions,
categorization (manual and rule-based) and reports by category. All data stays local.
Target platforms are macOS, Windows and Linux. The user interface is in German.

- Functional concept: [`docs/concept.md`](docs/concept.md)
- Architecture decisions: [`docs/adr/`](docs/adr/)
- Notes for contributors and coding agents: [`AGENTS.md`](AGENTS.md)

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs Python ≥ 3.12 itself if needed)
- Node.js 24 (LTS) and [pnpm](https://pnpm.io/) (the version is set in `frontend/package.json`)
- Additionally on Linux: GTK 3 and WebKitGTK for the window, plus the packages `uv sync`
  needs to build PyGObject (pywebview pins PyGObject 3.50, which still needs
  gobject-introspection 1.0). On Debian/Ubuntu:
  `sudo apt-get install libgirepository1.0-dev libcairo2-dev pkg-config gir1.2-webkit2-4.1`

## Data from before the renaming

Up to version 1.0.0 the app was called "Finanzplaner". Existing data stays in the old data
directory and is still used from there; old backups can be restored (ADR 0015).

## Development

Backend (in the `backend/` folder):

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy src
uv run localledger
```

Frontend (in the `frontend/` folder):

```bash
pnpm install
pnpm dev
pnpm test
pnpm lint && pnpm typecheck
pnpm build
```

### Starting the app

The backend serves the built frontend. Before the first start, therefore run `pnpm build`
once in the `frontend/` folder, then in the `backend/` folder:

```bash
uv run localledger
```

### Development mode

Start the backend without a window (in the `backend/` folder) and, in parallel, the Vite
dev server (in the `frontend/` folder):

```bash
uv run localledger --dev
```

```bash
pnpm dev
```

The dev server forwards `/api` to the backend and adds the session token (ADR 0008). Port
and token can be changed in both processes via `LOCALLEDGER_DEV_PORT` (default `8765`)
and `LOCALLEDGER_DEV_TOKEN`. `LOCALLEDGER_DEBUG=1` opens the window with developer tools.

## Building the app

The app is built with PyInstaller for the operating system it runs on (ADR 0010).
Build the frontend first, then in the `backend/` folder:

```bash
uv run --group build python packaging/build.py
```

Result in `backend/dist/`: `LocalLedger.app` (macOS) or the `LocalLedger` folder
(Windows, Linux), and an archive of it. `LocalLedger --check` checks a built app without
a window. The "Build" workflow in GitHub Actions builds for all three systems (on `v*` tags
or when started manually). The builds are not signed: on macOS, start the app the first
time via right-click → Open. On Linux, GTK 3 and WebKitGTK 4.1 must be installed.

## Server on the home network (Raspberry Pi)

`localledger --serve` starts the app without a window for browsers on the home network,
protected by a password (ADR 0013). Setup as a service: [`docs/raspberry-pi.md`](docs/raspberry-pi.md).

## Backup

In the app, under "Sicherung" (backup), all data can be saved to a file and restored
(ADR 0009). In server mode, the browser downloads the file. Before restoring, the app puts
a copy of the current data in the `Sicherungen` folder of the data directory.

Real bank exports belong in `data/`; the folder is not versioned.
