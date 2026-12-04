#!/usr/bin/env bash
# Napi titkosított mentés (ADR 0022, 5. pont): munkaterület és a Metabase saját adatbázisa,
# 30 napos megőrzéssel. A cri-backup.timer futtatja; kézzel: sudo systemctl start cri-backup.
set -euo pipefail
: "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD_FILE:?}"
# Lezárt (fel nem nyitott) kötetről nem mentünk: üres mappa mentése adatvesztést takarna el.
mountpoint -q /srv/cri || { echo "A /srv/cri nincs felcsatolva, nincs mentés." >&2; exit 1; }

# A Metabase H2-adatbázisa futás közben nem konzisztens: a mentés idejére leáll.
systemctl stop cri-metabase
trap 'systemctl start cri-metabase' EXIT
restic backup --tag daily /srv/cri/workspace /opt/cri/app/tools/metabase/.local
systemctl start cri-metabase
trap - EXIT

restic forget --tag daily --keep-daily 30 --prune
restic check
