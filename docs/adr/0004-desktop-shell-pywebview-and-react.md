# 0004 – Desktop shell with pywebview and React frontend

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Patrick

## Context

The app is to be a desktop application, the backend is Python (ADR 0002). There is no requirement for the frontend. Important for the MVP are an easy-to-use transaction table (filters, inline editing, multi-selection), charts for the report by category, and distribution as a single app that is as simple as possible.

## Decision

We build the frontend as a **web frontend with React + TypeScript (Vite)** and display it in a **native window via pywebview**. A single Python process starts FastAPI on `127.0.0.1` (random port, session token) and opens the window, which loads the built frontend. It is distributed with **PyInstaller** as one app per operating system (macOS, Windows, Linux; see ADR 0006).

WebView used per platform: WebKit (macOS), Edge WebView2 (Windows), WebKitGTK via pywebview's GTK backend (Linux; Qt WebEngine as a fallback).

In development mode, the frontend runs in the browser via the Vite dev server against the backend (`--dev`).

## Alternatives considered

- **Tauri + Python sidecar** – small, fast app with good OS integration; but the Rust toolchain and packaging the Python backend as a sidecar are too much effort for the MVP. Remains an upgrade path, since the frontend can be reused unchanged.
- **Electron + Python sidecar** – large, same sidecar problem, no advantage over Tauri.
- **PySide6 (Qt)** – Python only and real native widgets; charts and modern styling take more effort, UI code tightly coupled to Python. A good alternative if a single language matters more than the UI ecosystem. Patrick decided in favor of React on 2026-12-19.
- **NiceGUI / Flet** – very quick start with Python only, but less control over complex tables and charts.

## Consequences

- Positive: Large ecosystem for tables (TanStack Table) and charts (ECharts); clear separation of frontend and backend via a typed API (OpenAPI → TypeScript); the frontend is portable (browser, Tauri, Electron).
- Negative: Two languages and two toolchains (uv and pnpm). The window uses the system WebView (WebKit, WebView2, WebKitGTK), so rendering may differ between operating systems. On Linux, GTK/WebKitGTK system packages must be present or shipped along.
- Risk: The local API must be protected against access by other local websites (binding to 127.0.0.1 + session token, no open CORS configuration).
