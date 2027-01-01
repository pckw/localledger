#!/usr/bin/env bash
# Auf dem Raspberry Pi ausführen: sudo ./install.sh
# Installiert LocalLedger als Dienst. Ein erneuter Aufruf aktualisiert ihn;
# Daten und Passwort bleiben erhalten. Dienst, Benutzer und Pfade heißen weiter
# finanzplaner (früherer Name der App, ADR 0015).
set -euo pipefail

UV_VERSION=0.9.17
BASE=/opt/finanzplaner
DATA=/var/lib/finanzplaner
SETTINGS=/etc/default/finanzplaner
SERVICE_USER=finanzplaner
source_dir="$(cd "$(dirname "$0")" && pwd)"

if [ "$(id -u)" -ne 0 ]; then
  echo "Bitte mit sudo ausführen: sudo ./install.sh" >&2
  exit 1
fi
if [ ! -d "$source_dir/app/frontend/dist" ]; then
  echo "Das Paket ist unvollständig. Bitte mit paket.sh neu erstellen." >&2
  exit 1
fi
if [ "$(getconf LONG_BIT)" != 64 ]; then
  echo "Hinweis: Das System ist 32-bittig. Die Installation ist nur für 64 Bit vorgesehen"
  echo "und kann hier länger dauern oder fehlschlagen."
fi

echo "== Systempakete und Benutzer"
apt-get update -q
apt-get install -y -q curl ca-certificates
if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --user-group --home-dir "$DATA" --no-create-home \
    --shell /usr/sbin/nologin "$SERVICE_USER"
fi
install -d -m 700 -o "$SERVICE_USER" -g "$SERVICE_USER" "$DATA" "$DATA/Sicherungen"
install -d -m 755 "$BASE"

echo "== uv $UV_VERSION"
if [ "$("$BASE/bin/uv" --version 2>/dev/null | cut -d' ' -f2)" != "$UV_VERSION" ]; then
  curl -fsSL "https://astral.sh/uv/$UV_VERSION/install.sh" -o "$BASE/uv-install.sh"
  UV_INSTALL_DIR="$BASE/bin" UV_NO_MODIFY_PATH=1 sh "$BASE/uv-install.sh"
  rm "$BASE/uv-install.sh"
fi

echo "== Anwendung"
if systemctl cat finanzplaner.service >/dev/null 2>&1; then
  systemctl stop finanzplaner.service
fi
database="$DATA/localledger.sqlite"
if [ ! -f "$database" ]; then
  database="$DATA/finanzplaner.sqlite"
fi
if [ -f "$database" ]; then
  # Der Dienst steht, die Datei ist also in sich konsistent.
  copy="$DATA/Sicherungen/vor-update-$(date +%Y-%m-%d-%H%M%S).sqlite"
  install -m 600 -o "$SERVICE_USER" -g "$SERVICE_USER" "$database" "$copy"
  echo "Sicherheitskopie: $copy"
fi
rm -rf "$BASE/app"
cp -R "$source_dir/app" "$BASE/app"
chown -R root:root "$BASE/app"
chmod -R u=rwX,go=rX "$BASE/app"

# Ohne pywebview und dessen Linux-Pakete: Der Server öffnet kein Fenster.
(
  cd "$BASE/app/backend"
  export UV_PYTHON_INSTALL_DIR="$BASE/python" UV_CACHE_DIR="$BASE/cache"
  "$BASE/bin/uv" sync --frozen --no-dev --compile-bytecode \
    --python 3.13 --managed-python \
    --no-install-package pywebview --no-install-package pygobject \
    --no-install-package pycairo --no-install-package pygobject-stubs \
    --no-install-package proxy-tools
  .venv/bin/python -m compileall -q src alembic
)
rm -rf "$BASE/cache"

cat >"$BASE/bin/finanzplaner-passwort" <<EOF
#!/bin/sh
# Passwort des Servers festlegen: sudo $BASE/bin/finanzplaner-passwort
set -e
cd /
runuser -u $SERVICE_USER -- env LOCALLEDGER_DATA_DIR=$DATA \\
  $BASE/app/backend/.venv/bin/localledger --set-password
systemctl try-restart finanzplaner.service
EOF
chmod 755 "$BASE/bin/finanzplaner-passwort"

echo "== Dienst"
install -m 644 "$source_dir/finanzplaner.service" /etc/systemd/system/finanzplaner.service
if [ ! -f "$SETTINGS" ]; then
  cat >"$SETTINGS" <<'EOF'
# Einstellungen des LocalLedger-Servers. Nach Änderungen:
#   sudo systemctl restart finanzplaner
LOCALLEDGER_PORT=8080
# Weitere Namen, unter denen der Server im Browser aufgerufen wird (mit Komma getrennt):
#LOCALLEDGER_HOSTNAMES=finanzen.example
EOF
fi
systemctl daemon-reload

if [ ! -f "$DATA/server-passwort" ]; then
  until "$BASE/bin/finanzplaner-passwort"; do
    echo "Bitte noch einmal versuchen (Abbruch mit Strg+C)."
  done
fi
systemctl enable --quiet finanzplaner.service
systemctl restart finanzplaner.service

# Wie in der App: Der neue Name der Einstellung gilt vor dem alten.
port="$(sed -n 's/^LOCALLEDGER_PORT=//p' "$SETTINGS" | tail -n 1)"
port="${port:-$(sed -n 's/^FINANZPLANER_PORT=//p' "$SETTINGS" | tail -n 1)}"
port="${port:-8080}"
echo "== Warte auf den Start (auf dem Pi 3 bis zu einer Minute)"
for _ in $(seq 60); do
  if curl -fs -o /dev/null "http://127.0.0.1:$port/anmelden"; then
    address="$(hostname -I | tr ' ' '\n' | grep -m 1 -F . || true)"
    echo "LocalLedger läuft: http://${address:-$(hostname)}:$port/"
    exit 0
  fi
  sleep 1
done
echo "Der Dienst antwortet nicht. Meldungen anzeigen:" >&2
echo "  sudo journalctl -u finanzplaner -n 50" >&2
exit 1
