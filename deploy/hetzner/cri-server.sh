#!/usr/bin/env bash
# CRI on a Hetzner Cloud server (ADR 0021). Run from the repository root on the Mac.
#
#   deploy/hetzner/cri-server.sh plan                  server types and prices (no cost)
#   deploy/hetzner/cri-server.sh create <type> [loc]   create the server (costs money)
#   deploy/hetzner/cri-server.sh deploy                push the current commit and restart
#   deploy/hetzner/cri-server.sh status                services and HTTPS check
#   deploy/hetzner/cri-server.sh ssh                   shell on the server
#
# Secrets never enter the repository or the chat: they live in ~/.config/cri (chmod 700).
set -euo pipefail
CONF="$HOME/.config/cri"
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
NAME="cri"
KEY="$CONF/ssh/cri_hetzner"
umask 077
mkdir -p "$CONF/ssh"

token() {
  [ -s "$CONF/hcloud_token" ] || { echo "Nincs Hetzner-kulcs: futtasd az Asztalon a Hetzner kulcs megadása ikont."; exit 1; }
  HCLOUD_TOKEN="$(cat "$CONF/hcloud_token")"
  export HCLOUD_TOKEN
}
server_ip() { hcloud server ip "$NAME"; }
host_name() { echo "$(server_ip | tr . -).sslip.io"; }
ssh_() { ssh -i "$KEY" -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$CONF/ssh/known_hosts" "root@$(server_ip)" "$@"; }

cmd_plan() {
  token
  echo "Helyszínek: fsn1 (Falkenstein, DE), nbg1 (Nürnberg, DE), hel1 (Helsinki, FI)"
  hcloud server-type list -o columns=name,cores,memory,disk,architecture
  echo
  echo "Havi ár a választott helyen: hcloud server-type describe <típus>"
}

cmd_create() {
  token
  local type="${1:?szervertípus kell, pl. cx33}" loc="${2:-fsn1}"
  [ -f "$KEY" ] || ssh-keygen -t ed25519 -N "" -C "cri-deploy" -f "$KEY" >/dev/null
  hcloud ssh-key describe cri-deploy >/dev/null 2>&1 || hcloud ssh-key create --name cri-deploy --public-key-from-file "$KEY.pub"
  if ! hcloud firewall describe cri-web >/dev/null 2>&1; then
    hcloud firewall create --name cri-web
    for p in 22 80 443; do
      hcloud firewall add-rule cri-web --direction in --protocol tcp --port "$p" --source-ips 0.0.0.0/0 --source-ips ::/0
    done
  fi
  hcloud server create --name "$NAME" --type "$type" --location "$loc" --image ubuntu-24.04 \
    --ssh-key cri-deploy --firewall cri-web --user-data-from-file "$HERE/cloud-init.yaml"
  echo "Várakozás az első indításra (2–5 perc)…"
  for _ in $(seq 1 90); do
    if ssh_ test -f /var/lib/cloud/instance/cri-ready 2>/dev/null; then echo "A szerver kész: $(server_ip)"; return; fi
    sleep 10
  done
  echo "Az első indítás még fut; próbáld újra: $0 status"; exit 1
}

logins() {
  # Two logins, generated once; passwords only in $CONF/logins.txt.
  if [ ! -s "$CONF/logins.txt" ]; then
    for u in adam fruzsina; do printf '%s %s\n' "$u" "$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-20)"; done > "$CONF/logins.txt"
  fi
}

cmd_deploy() {
  token
  logins
  local host commit
  host="$(host_name)"
  commit="$(git -C "$ROOT" rev-parse --short HEAD)"
  echo "Telepítés: $commit → https://$host"
  git -C "$ROOT" archive --format=tar HEAD | ssh_ "rm -rf /srv/cri/app.new && mkdir -p /srv/cri/app.new && tar -x -C /srv/cri/app.new"
  # The AI key, if this Mac has one: copied file to file, never printed.
  if [ -s "$ROOT/.env" ] && grep -q '^ANTHROPIC_API_KEY=' "$ROOT/.env"; then
    grep '^ANTHROPIC_API_KEY=' "$ROOT/.env" | ssh_ "umask 077; cat > /srv/cri/engine.env"
  fi
  # Caddy users: bcrypt hashes made on the server from the passwords sent over SSH.
  local users=""
  while read -r u p; do
    users+="		$u $(printf '%s' "$p" | ssh_ 'caddy hash-password --plaintext "$(cat)"')"$'\n'
  done < "$CONF/logins.txt"
  sed -e "s|{{HOST}}|$host|" -e "s|{{ACME_EMAIL}}|${CRI_ACME_EMAIL:-admin@$host}|" "$HERE/Caddyfile.tmpl" \
    | awk -v users="$users" '{ if ($0 == "{{USERS}}") printf "%s", users; else print }' \
    | ssh_ "cat > /etc/caddy/Caddyfile && caddy validate --config /etc/caddy/Caddyfile >/dev/null"
  ssh_ bash -s <<REMOTE
set -euo pipefail
cd /srv/cri
[ -d app ] && rm -rf app.old && mv app app.old
mv app.new app
chown -R cri:cri /srv/cri
chmod 600 /srv/cri/engine.env 2>/dev/null || true
cp app/deploy/hetzner/cri-engine.service app/deploy/hetzner/cri-web.service /etc/systemd/system/
sudo -u cri env UV_CACHE_DIR=/srv/cri/.cache/uv bash -c 'cd app && uv sync --frozen --no-dev --group api'
PLAYWRIGHT_BROWSERS_PATH=/srv/cri/.cache/ms-playwright bash -c 'cd app && .venv/bin/playwright install-deps chromium >/dev/null'
sudo -u cri env PLAYWRIGHT_BROWSERS_PATH=/srv/cri/.cache/ms-playwright bash -c 'cd app && .venv/bin/playwright install chromium >/dev/null'
sudo -u cri env HOME=/srv/cri NEXT_PUBLIC_CRI_API_URL=/ CRI_API_INTERNAL_URL=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1 \
  bash -c 'cd app/frontend && npm ci --include=dev --no-audit --no-fund >/dev/null && npm run build >/dev/null'
systemctl daemon-reload
systemctl enable --now cri-engine cri-web >/dev/null
systemctl restart cri-engine cri-web
systemctl reload caddy
REMOTE
  echo "Kész: https://$host  (belépési adatok: $CONF/logins.txt)"
}

cmd_status() {
  token
  ssh_ "systemctl is-active cri-engine cri-web caddy; curl -s -o /dev/null -w 'engine %{http_code}\n' http://127.0.0.1:8000/api/health"
  curl -s -o /dev/null -w "https %{http_code} (401 = login kell, rendben)\n" "https://$(host_name)/"
}

case "${1:-}" in
  plan) cmd_plan ;;
  create) shift; cmd_create "$@" ;;
  deploy) cmd_deploy ;;
  status) cmd_status ;;
  ssh) token; ssh_ ;;
  *) sed -n '2,10p' "$0"; exit 1 ;;
esac
