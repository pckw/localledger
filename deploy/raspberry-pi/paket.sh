#!/usr/bin/env bash
# Auf dem Entwicklungsrechner ausführen: baut das Frontend und packt alles, was
# der Raspberry Pi braucht, in ein Archiv. Enthält keine Kontodaten.
set -euo pipefail

root="$(cd "$(dirname "$0")/../.." && pwd)"
target="$root/deploy/raspberry-pi/dist"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT

(cd "$root/frontend" && pnpm install --frozen-lockfile && pnpm build)

package="$stage/localledger-server"
mkdir -p "$package/app/backend" "$package/app/frontend" "$target"
cp "$root/backend/pyproject.toml" "$root/backend/uv.lock" "$root/backend/alembic.ini" \
  "$package/app/backend/"
cp -R "$root/backend/src" "$root/backend/alembic" "$package/app/backend/"
cp -R "$root/frontend/dist" "$package/app/frontend/dist"
cp "$root/deploy/raspberry-pi/install.sh" "$root/deploy/raspberry-pi/finanzplaner.service" \
  "$package/"
cp -R "$root/deploy/raspberry-pi/nginx" "$package/nginx"
find "$package" \( -name __pycache__ -o -name .DS_Store \) -prune -exec rm -rf {} +
chmod +x "$package/install.sh"

# COPYFILE_DISABLE: keine macOS-Zusatzdateien (._*) ins Archiv schreiben.
COPYFILE_DISABLE=1 tar -czf "$target/localledger-server.tar.gz" -C "$stage" localledger-server
echo "Fertig: $target/localledger-server.tar.gz"
