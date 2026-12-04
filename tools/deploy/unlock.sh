#!/usr/bin/env bash
# Újraindítás után: a titkosított adatkötet felnyitása és a szolgáltatások indítása
# (ADR 0022, 4. pont). Rootként: sudo /opt/cri/app/tools/deploy/unlock.sh
# A LUKS-jelmondat nincs a szerveren; a cryptsetup kéri be.
set -euo pipefail
DEVICE="${CRI_DATA_DEVICE:?Add meg a kötet eszközét, pl. CRI_DATA_DEVICE=/dev/disk/by-id/scsi-0HC_Volume_123}"
if ! mountpoint -q /srv/cri; then
  [ -e /dev/mapper/cri-data ] || cryptsetup open "$DEVICE" cri-data
  mount /srv/cri
fi
systemctl start cri-api cri-web cri-metabase
systemctl --no-pager --lines=0 status cri-api cri-web cri-metabase
