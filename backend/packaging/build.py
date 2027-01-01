"""Build the desktop app with PyInstaller for the current OS (ADR 0010).

Run from ``backend/`` after ``pnpm build`` in ``frontend/``::

    uv run --group build python packaging/build.py

Result in ``backend/dist/``: the app (``LocalLedger.app`` on macOS, a
``LocalLedger`` folder elsewhere) and an archive of it for distribution.
PyInstaller cannot cross-compile, so every OS builds its own package (CI matrix).
"""

import platform
import shutil
import subprocess
import sys
from pathlib import Path

import PyInstaller.__main__

from localledger import __version__

APP_NAME = "LocalLedger"
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
FRONTEND_DIST = REPO_DIR / "frontend" / "dist"
MIGRATIONS = BACKEND_DIR / "alembic"
DIST_DIR = BACKEND_DIR / "dist"
WORK_DIR = BACKEND_DIR / "build"
ENTRY_SCRIPT = Path(__file__).resolve().parent / "entry.py"

# pywebview picks its window backend at run time; name the one for this OS.
WINDOW_BACKENDS = {
    "darwin": ["webview.platforms.cocoa"],
    "win32": ["webview.platforms.winforms", "webview.platforms.edgechromium"],
    "linux": ["webview.platforms.gtk", "gi.repository.WebKit2"],
}
# Imported by uvicorn and Alembic by name, not found by static analysis.
DYNAMIC_IMPORTS = ["uvicorn", "localledger"]


def platform_tag() -> str:
    system = {"darwin": "macos", "win32": "windows"}.get(sys.platform, "linux")
    machine = platform.machine().lower().replace("amd64", "x86_64").replace("aarch64", "arm64")
    return f"{system}-{machine}"


def data_arg(source: Path, target: str) -> str:
    return f"{source}{';' if sys.platform == 'win32' else ':'}{target}"


def run_pyinstaller() -> Path:
    if not (FRONTEND_DIST / "index.html").is_file():
        sys.exit(f"Frontend nicht gebaut: {FRONTEND_DIST} fehlt. Erst `pnpm build` ausführen.")
    backend = next(
        (mods for key, mods in WINDOW_BACKENDS.items() if sys.platform.startswith(key)), []
    )
    args = [
        str(ENTRY_SCRIPT),
        "--name",
        APP_NAME,
        "--noconfirm",
        "--clean",
        "--windowed",
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(WORK_DIR),
        "--specpath",
        str(WORK_DIR),
        # Next to the package, where config.py and db/migrate.py look for them.
        "--add-data",
        data_arg(FRONTEND_DIST, "localledger/web"),
        "--add-data",
        data_arg(MIGRATIONS, "localledger/_alembic"),
        "--osx-bundle-identifier",
        "de.localledger.app",
    ]
    for module in DYNAMIC_IMPORTS:
        args += ["--collect-submodules", module]
    for module in backend:
        args += ["--hidden-import", module]
    PyInstaller.__main__.run(args)
    if sys.platform == "darwin":
        return DIST_DIR / f"{APP_NAME}.app"
    return DIST_DIR / APP_NAME


def archive(app: Path) -> Path:
    base = DIST_DIR / f"{APP_NAME}-{__version__}-{platform_tag()}"
    if sys.platform == "darwin":
        # ditto keeps the symlinks and attributes an app bundle needs.
        target = base.parent / f"{base.name}.zip"
        target.unlink(missing_ok=True)
        subprocess.run(
            ["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(app), str(target)],
            check=True,
        )
        return target
    fmt = "zip" if sys.platform == "win32" else "gztar"
    return Path(shutil.make_archive(str(base), fmt, root_dir=DIST_DIR, base_dir=app.name))


def main() -> None:
    app = run_pyinstaller()
    print(f"App: {app}")
    print(f"Archiv: {archive(app)}")


if __name__ == "__main__":
    main()
