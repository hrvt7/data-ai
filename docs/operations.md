# Üzemeltetés: Hetzner-szerver, csak VPN-en keresztül (ADR 0022)

Ez a leírás a [ADR 0022](adr/0022-hetzner-hosting.md) döntését valósítja meg. A fájlok a `tools/deploy/` mappában vannak. **Titok (API-kulcs, LUKS-jelmondat, restic-jelszó, WireGuard-privátkulcs) soha nem kerül a repóba**; a példafájlokban (`*.example`) csak helyőrző áll.

> Állapot: a leírás és a fájlok elkészültek és automatikus teszt ellenőrzi őket (`tests/unit/test_deploy.py`), de **valódi szerveren még nem futottak**. Az első felállításnál a lépéseket Ádám végzi, és az eltéréseket ide visszavezetjük.

## Felépítés

```
Ádám / Fruzsina laptopja ── WireGuard (UDP 51820) ──► Hetzner-szerver (Németország)
                                                       │
                                     10.8.0.1:80 ─ Caddy ─┬─ /api/*  → 127.0.0.1:8000  cri-api (FastAPI)
                                                          └─ minden más → 127.0.0.1:3000  cri-web (Next.js)
                                     10.8.0.1:3001 ─ Caddy ── 127.0.0.1:3001  cri-metabase

/srv/cri            titkosított (LUKS) Hetzner Volume: munkaterület (ügyféladat)
/opt/cri/app        a repó címkézett verziója, a `cri` felhasználó tulajdona
/etc/cri/*.env      beállítások és titkok (root, 600) – nincs gitben
```

- Az interneten csak a WireGuard-port nyitott. A **Caddy** az egyetlen folyamat, amely a VPN-címen (`10.8.0.1`) figyel; minden más a `127.0.0.1`-en.
- A böngésző a felületet és a motor-API-t ugyanarról a címről (`http://10.8.0.1`) éri el. Ezért kell a Caddy: a felület a böngészőből közvetlenül hívja az API-t (`NEXT_PUBLIC_CRI_API_URL`).
- Alkalmazásszintű bejelentkezés nincs: a hozzáférés eszközönkénti WireGuard-kulcs. A Metabase-nek saját belépése van (ADR 0019).

## 1. Szerver felállítása (egyszer)

1. **Hetzner Cloud:** új szerver Falkenstein vagy Nürnberg helyszínen, Ubuntu 24.04, 4 vCPU / 16 GB RAM, SSH-kulccsal. Mellé egy **Volume** a munkaterületnek (indulásnak 50 GB), automatikus felcsatolás **nélkül**. **Cloud Firewall:** bejövő forgalom csak UDP 51820, valamint ideiglenesen TCP 22 a saját IP-címedről (a 4. lépés után törlöd).
2. **Adatfeldolgozási szerződés (AVV)** megkötése a Hetzner-fiókban (Cloud Console → szerződések). Ez az ügyfél-AVV alvállalkozói listájára kerül (P2-06).
3. **Alapcsomagok** (rootként):

   ```bash
   apt-get update && apt-get -y upgrade
   ```

   ```bash
   apt-get install -y git curl ufw wireguard cryptsetup restic caddy unattended-upgrades
   ```

   - Node 22: a Node.js hivatalos telepítési útmutatója szerint (a csomagnak `/usr/bin/node`-ra kell kerülnie).
   - uv: az uv hivatalos telepítője, rendszerszinten (`/usr/local/bin/uv`).
   - Ha a `caddy` csomag nincs az Ubuntu-tárolóban, a Caddy hivatalos apt-tárolójából.
4. **WireGuard:** a `tools/deploy/wg0.conf.example` alapján `/etc/wireguard/wg0.conf` (600). Kulcspár: `wg genkey | tee priv | wg pubkey > pub`. Eszközönként egy `[Peer]` blokk és egy saját cím (10.8.0.2, 10.8.0.3, …); az eszköz a saját privát kulcsát soha nem küldi el. Indítás: `systemctl enable --now wg-quick@wg0`. Ha a VPN-ről működik az SSH, a Cloud Firewallból töröld a 22-es szabályt.
5. **Tűzfal a gépen:**

   ```bash
   ufw default deny incoming && ufw allow 51820/udp && ufw allow in on wg0 to any port 22,80,3001 proto tcp && ufw enable
   ```

6. **SSH:** a `/etc/ssh/sshd_config`-ban `PasswordAuthentication no`, `PermitRootLogin no`, `ListenAddress 10.8.0.1`; utána `systemctl restart ssh`. Vészhelyzetben a Hetzner webkonzolja ad hozzáférést.
7. **Automatikus biztonsági frissítés:** `dpkg-reconfigure -plow unattended-upgrades`. Napló-megőrzés: `/etc/systemd/journald.conf`-ban `MaxRetentionSec=30day`.
8. **Felhasználó és mappák:**

   ```bash
   useradd --system --home-dir /opt/cri --create-home --shell /usr/sbin/nologin cri && mkdir -p /srv/cri /etc/cri
   ```

9. **Titkosított adatkötet** (a jelmondatot Ádám jelszókezelőjében tárold; a szerveren nincs):

   ```bash
   cryptsetup luksFormat /dev/disk/by-id/scsi-0HC_Volume_<azonosító>
   ```

   ```bash
   cryptsetup open /dev/disk/by-id/scsi-0HC_Volume_<azonosító> cri-data && mkfs.ext4 /dev/mapper/cri-data
   ```

   Az `/etc/fstab`-ba: `/dev/mapper/cri-data /srv/cri ext4 noauto,nofail 0 2` (a `noauto` miatt újraindításkor nem csatolódik fel magától). Utána:

   ```bash
   mount /srv/cri && mkdir -p /srv/cri/workspace && chown -R cri:cri /srv/cri
   ```

10. **Beállítások:** a `tools/deploy/cri.env.example` → `/etc/cri/cri.env` (root, 600; ide kerül az `ANTHROPIC_API_KEY`), a `web.env.example` → `/etc/cri/web.env` (644), a `backup.env.example` → `/etc/cri/backup.env` (600). A `/etc/cri/unlock.env`-be írd be: `CRI_DATA_DEVICE=/dev/disk/by-id/scsi-0HC_Volume_<azonosító>`.
11. **A repó:** a repó privát, ezért a szerver egy csak olvasási jogú **deploy key**-t kap (GitHub → a repó beállításai → Deploy keys). A kulcspár a `cri` felhasználóé (`/opt/cri/.ssh/`), a nyilvános felét adod meg a GitHubon. Klónozás:

    ```bash
    runuser -u cri -- git clone git@github.com:hrvt7/data-ai.git /opt/cri/app
    ```

12. **Szolgáltatások:** a `tools/deploy/systemd/*` fájlok → `/etc/systemd/system/`, a `tools/deploy/Caddyfile` → `/etc/caddy/Caddyfile`. A Caddy a VPN-cím után induljon: `systemctl edit caddy` → `[Unit]` alá `After=wg-quick@wg0.service` és `Requires=wg-quick@wg0.service`. Utána:

    ```bash
    systemctl daemon-reload && systemctl enable cri-api cri-web cri-metabase cri-backup.timer && systemctl restart caddy
    ```

13. **Első telepítés:** 3. pont (Telepítés). Utána egyszer, rootként, a Chromium rendszerfüggőségei: `/opt/cri/app/.venv/bin/playwright install-deps chromium`. Végül a Metabase egyszeri beállítása a `cri` felhasználóként: `tools/metabase/setup.sh /srv/cri/workspace`, majd a `tools/metabase/configure.py` (ADR 0019).
14. **Mentés előkészítése:** Hetzner Storage Box (Németország), SSH-kulcsos eléréssel a root felhasználónak; a jelszófájl: `/etc/cri/restic.pass` (600, tartalma Ádám jelszókezelőjében is). Tároló létrehozása: `set -a; . /etc/cri/backup.env; restic init`. Próbamentés: `systemctl start cri-backup` és `journalctl -u cri-backup`.

## 2. Újraindítás után

A titkosított kötet nem nyílik fel magától, ezért a szolgáltatások addig nem futnak (`RequiresMountsFor=/srv/cri`). VPN-en belépve:

```bash
sudo bash -c 'set -a; . /etc/cri/unlock.env; /opt/cri/app/tools/deploy/unlock.sh'
```

A szkript bekéri a LUKS-jelmondatot, felcsatolja a `/srv/cri`-t, és elindítja a szolgáltatásokat.

## 3. Telepítés és visszaállás

- Csak **címkézett** verzió megy ki, és csak olyan, amelyen a GitHub CI zöld (a szkript ezt nem tudja ellenőrizni: ez a telepítő felelőssége). Címke: `vÉÉÉÉ.HH.N`, pl. `v2026.12.1`.
- Telepítés:

  ```bash
  sudo /opt/cri/app/tools/deploy/deploy.sh v2026.12.1
  ```

  A szkript: letölti a címkét, `uv sync --locked`, Chromium, `npm ci` és build (a `web.env` címével), újraindítja a szolgáltatásokat, és megvárja, hogy az API és a felület válaszoljon. Az aktuális címke a `/opt/cri/deployed-tag`, az előző a `/opt/cri/previous-tag` fájlban van.
- **Visszaállás:** ugyanez a parancs az előző címkével.

## 4. VPN-hozzáférés kiadása és visszavonása

- **Új eszköz:** az eszközön `wg genkey | tee priv | wg pubkey`; a nyilvános kulcs új `[Peer]` blokkba kerül a szerveren, saját címmel; `systemctl restart wg-quick@wg0`. Az eszköz konfigurációja: `Address = 10.8.0.N/32`, `AllowedIPs = 10.8.0.0/24`, `Endpoint = <szerver nyilvános IP>:51820`.
- **Visszavonás** (elveszett laptop, távozó munkatárs): a `[Peer]` blokk törlése, `systemctl restart wg-quick@wg0`; ha az eszközön Metabase-jelszó is volt, azt is cseréld.

## 5. Mentés és visszaállítási próba

- A `cri-backup.timer` naponta 02:30-kor menti a munkaterületet és a Metabase adatbázisát (a mentés idejére a Metabase leáll); a megőrzés 30 nap. Ellenőrzés: `systemctl list-timers cri-backup.timer` és `journalctl -u cri-backup`. Hibás mentésnél a `systemctl --failed` mutatja.
- **Havi visszaállítási próba** (Ádám):

  ```bash
  sudo bash -c 'set -a; . /etc/cri/backup.env; restic restore latest --target /srv/cri/restore-test'
  ```

  A visszaállított feltöltésből készíts riportot (`cri report <feltöltés mappája>/… --out /srv/cri/restore-test/riport`), és vesd össze az éles riporttal. A próbát a dátummal jegyezd fel; utána töröld a `/srv/cri/restore-test` mappát.

## 6. Ügyfél adatának törlése

A megbízás végén, az AVV-ben vállalt határidőn belül:

1. A munkaterületből törlöd az ügyfél mappáját (`/srv/cri/workspace/…`), és ha a BI-export ebből az ügyfélből készült, a `bi/current` mappát is.
2. A mentésekből a 30 napos megőrzés végével tűnik el; ha az AVV azonnali törlést kér: `restic forget` az érintett pillanatképekre, majd `restic prune`.
3. Feljegyzed: ki, mikor, melyik ügyfél (a törlési naplót a szerveren kívül, Ádám vezeti).

## 7. Mi nincs még kész

- Riasztás hibás mentésről vagy leállt szolgáltatásról (ma: kézi ellenőrzés `systemctl --failed`-del).
- A szkriptek az első valódi felállításon még nem futottak; a tapasztalatokat ide és a `tools/deploy/` fájlokba vezetjük vissza.
