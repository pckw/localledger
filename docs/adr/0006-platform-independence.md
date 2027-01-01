# 0006 – Support for macOS, Windows and Linux

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Patrick

## Context

Development starts on macOS. Later, however, the app should also run on Windows and Linux. If platform issues are only considered at the end, typical errors arise: hard-coded paths, files without an explicit encoding (the default on Windows is not UTF-8), OS-specific libraries, untested WebViews.

## Decision

Finanzplaner supports **macOS, Windows and Linux** as target platforms. It follows that:

- Platform-independent code from the start: paths via `pathlib` and `platformdirs`, files always with an explicit encoding, no shell calls and no OS-specific libraries in the backend. Unavoidable special cases are encapsulated in `platform/`.
- **CI from AP0**: Backend tests run on macOS, Windows and Linux runners.
- **Distribution**: PyInstaller builds for each platform on the respective OS (CI build matrix, AP12). Simple packages at first (`.app`, folder with `.exe`, AppImage or folder), installers and signing later.
- The window uses the system WebView (ADR 0004): WebKit, Edge WebView2, WebKitGTK. The frontend is not checked in Chromium only.
- For the MVP, the app must start on all three platforms and be able to run the core workflow (import, categorize, report); visual polish is done primarily on macOS.

## Alternatives considered

- **macOS only at first, porting later** – faster start, but hidden platform dependencies become expensive.
- **Browser app instead of desktop app** – would avoid platform questions, but contradicts the wish for a desktop app.

## Consequences

- Positive: Platform errors show up early in CI; packaging is not a major project at the end.
- Negative: Somewhat more CI effort; manual tests of the desktop shell on three systems (possibly in VMs).
- Linux builds need GTK/WebKitGTK; code signing for macOS and Windows is not necessary at first for private use, but its absence can cause warnings at startup.
