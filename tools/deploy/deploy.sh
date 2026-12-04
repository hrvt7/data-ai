#!/usr/bin/env bash
# Egy címkézett verzió telepítése a szerverre (ADR 0022, 7. pont). Rootként futtasd:
#   sudo /opt/cri/app/tools/deploy/deploy.sh v2026.12.1
# Csak olyan címkét telepíts, amelyen a CI zöld. Visszaállás: ugyanez az előző címkével
# (az előző címke a /opt/cri/deployed-tag fájlban van).
set -euo pipefail
TAG="${1:?Használat: deploy.sh <címke>}"
APP=/opt/cri/app
AS_CRI=(runuser -u cri --)

mountpoint -q /srv/cri || { echo "A /srv/cri nincs felcsatolva: előbb unlock.sh." >&2; exit 1; }
set -a
# shellcheck source=/dev/null
source /etc/cri/web.env
set +a

cd "$APP"
"${AS_CRI[@]}" git fetch --tags --force origin
"${AS_CRI[@]}" git -c advice.detachedHead=false checkout --force "refs/tags/$TAG"
"${AS_CRI[@]}" uv sync --locked --no-dev --group api
"${AS_CRI[@]}" env PLAYWRIGHT_BROWSERS_PATH=/opt/cri/ms-playwright .venv/bin/playwright install chromium
cd "$APP/frontend"
"${AS_CRI[@]}" npm ci
"${AS_CRI[@]}" env NEXT_PUBLIC_CRI_API_URL="$NEXT_PUBLIC_CRI_API_URL" npm run build

systemctl restart cri-api cri-web cri-metabase
for url in http://127.0.0.1:8000/api/health http://127.0.0.1:3000/; do
  for _ in $(seq 30); do curl -fsS -o /dev/null "$url" && break; sleep 2; done
  curl -fsS -o /dev/null "$url" || { echo "Nem válaszol: $url" >&2; exit 1; }
done
cp -f /opt/cri/deployed-tag /opt/cri/previous-tag 2>/dev/null || true
echo "$TAG" > /opt/cri/deployed-tag
echo "Telepítve: $TAG"
