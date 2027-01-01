# 0010 – Distribution with PyInstaller as a folder build

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Patrick

## Context

ADR 0004 and 0006 specify PyInstaller and a CI build matrix, "simple packages at first, installers and signing later". For AP12, the details were open: build mode, inclusion of frontend and migrations, Linux package format and when CI builds.

## Decision

- **Folder build (`--onedir`, `--windowed`)** instead of a single file: the app starts faster and does not unpack anything into temporary folders. macOS gets `Finanzplaner.app`, Windows and Linux a `Finanzplaner` folder with the executable.
- **Archives per platform:** `Finanzplaner-<version>-<os>-<arch>.zip` (macOS with `ditto`, so that the app bundle stays intact, and Windows) or `.tar.gz` (Linux).
- **Frontend and migrations** are in the package under `finanzplaner/web` and `finanzplaner/_alembic`. The code looks there first and falls back to `frontend/dist` and `backend/alembic` in a source checkout.
- **Build script** `backend/packaging/build.py` (Python instead of a `.spec` file, runs the same way on all three systems). PyInstaller is in the uv group `build` and is not a runtime dependency.
- **Startup check** `finanzplaner --check`: creates the database, starts the server, checks the frontend and the window library, and exits without a window. CI runs it with the built app (Definition of Done of AP12).
- **CI:** separate workflow `build.yml`, runs on `v*` tags and manually. The archives are workflow artifacts. No automatic publication as a release.
- **Linux:** WebKitGTK is not fully bundled. GTK 3 and WebKitGTK 4.1 must be installed on the target system (`gir1.2-webkit2-4.1`). No AppImage in the MVP.
- **No signing** in the MVP. macOS (Gatekeeper) and Windows (SmartScreen) warn at the first start.

## Alternatives considered

- **`--onefile`:** one file, but slow startup and unpacking at every start. On macOS, `.app` makes more sense anyway.
- **Build on every push:** catches packaging errors earlier, but costs a lot of CI time on three systems. Can be added later.
- **AppImage for Linux:** ships WebKitGTK along, but takes a lot of effort. Left for later.

## Consequences

- Positive: One command builds the app locally. CI proves on all three systems that the built app starts without a development environment.
- Negative: The window itself is not opened in CI; `--check` only loads the window library.
- Negative: Warnings at the first start as long as the app is not signed. On macOS: right-click → Open.
