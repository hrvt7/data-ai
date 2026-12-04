# ADR 0022 – Üzemeltetés Hetzner-szerveren, csak VPN-en keresztül

- **Állapot:** Elfogadva (Ádám, 2026-12-04: „elfogadom”)
- **Dátum:** 2026-12-04
- **Döntéshozók:** Ádám (jóváhagyás, üzemeltetés), Fruzsina (adatkezelés az ügyfél felé), Claude Code (javaslat)

## Kontextus

Ma a rendszer egy fejlesztői gépen fut: a FastAPI csak a `127.0.0.1` címen figyel, hitelesítés nélkül (ADR 0010). A Metabase szintén helyben fut (`127.0.0.1:3001`, ADR 0019). A Vercelen csak demóadat van (ADR 0012). A P2-07-ben megérkezik az első valódi ügyféladat, amelyet nem lehet laptopon tartani: nincs mentés, és ha a gép elveszik, az adat is. Ádám döntése: az üzemeltetés Hetzner-szerverre kerül.

Kötöttségek:

- CLAUDE.md 2.: felhőadatbázis, hitelesítés, ügyfélportál és az API nyilvános hálózatra tétele csak kérésre, ADR-rel jöhet.
- CLAUDE.md 1.: belső eszköz, ügyfél nem lép be. Felhasználó csak Ádám és Fruzsina.
- Projektenként egy `.duckdb` fájl; két ügyfél adata soha nincs ugyanabban a fájlban.
- Az ügyféladat a GDPR szerinti adatfeldolgozás (AVV/DPA, P2-06). Az EU-n belüli, németországi tárolás eladási érv a DACH-ügyfeleknél.
- Titok nem kerülhet a repóba (CLAUDE.md 5.).

## Döntés

**1. Szerver:** egy Hetzner Cloud szerver német adatközpontban (Falkenstein vagy Nürnberg), Ubuntu 24.04 LTS-sel. Induló méret: 4 vCPU és 16 GB RAM. A DuckDB és a Chromium-alapú PDF memóriát igényel; az első valódi adatfutás után mérjük és módosítjuk. Egy szerver szolgál ki minden ügyfelet. Az elkülönítés ugyanaz, mint ma: ügyfelenként munkaterület, projektenként `.duckdb`. Ha egy ügyfél külön szervert kér, az új példány ugyanezzel a leírással áll fel.

**2. Hozzáférés: csak VPN-ről, nyilvános webes felület nélkül.**

- Az interneten egyetlen port nyitott: a WireGuard UDP-portja. Ezt a Hetzner Cloud Firewall és a szerver tűzfala (`ufw`) is kikényszeríti.
- Ádám és Fruzsina eszközei egyenként kapnak WireGuard-kulcsot. A hozzáférés eszközszintű; elveszett eszköz kulcsa egy lépésben visszavonható.
- A Next.js-felület és a Metabase csak a VPN belső címén figyel (pl. `10.8.0.1`). A VPN-alagút titkosít, ezért ezen belül nem kell külön TLS-tanúsítvány.
- **A FastAPI továbbra is csak a `127.0.0.1` címen figyel**; a böngésző a Next.js-szerveren keresztül éri el, ahogy ma (ADR 0010). Az API nem kerül nyilvános hálózatra.
- SSH csak kulccsal, jelszó nélkül, root-belépés nélkül, és csak a VPN-ről. Vészhelyzetben a Hetzner webkonzolja ad hozzáférést.
- Ennek következtében **alkalmazásszintű bejelentkezés nem készül.** Ha később ügyfél is belépne (portál), az új ADR.

**3. Folyamatok:** systemd-egységek, egy külön, nem root `cri` felhasználó nevében. Egységek: `cri-api` (uvicorn), `cri-web` (`next start`), `cri-metabase`. Konténer (Docker) nem kell: három folyamat, egy gép.

**4. Titkosítás nyugalmi állapotban:** a munkaterület (`CRI_WORKSPACE`) egy külön Hetzner Volume-on van, LUKS-titkosítással. A jelmondat nem a szerveren van: újraindítás után Ádám nyitja fel SSH-n. Ennek ára, hogy újraindítás után a szolgáltatás a felnyitásig áll. Belső eszköznél ez elfogadható.

**5. Mentés:**

- **Eszköz és cél:** `restic` naponta, kliensoldali titkosítással, egy Hetzner Storage Boxba (szintén Németországban).
- **Mit mentünk:** a munkaterületet és a Metabase saját adatbázisát.
- **Megőrzés:** 30 nap; kifutás után az adat a mentésből is törlődik.
- **Kulcsok:** a mentési jelszó a szerveren és Ádám jelszókezelőjében van, máshol nem.
- **Visszaállítási próba:** havonta egyszer, egy próbakönyvtárba. A mentés csak akkor számít működőnek, ha a visszaállított feltöltésből ugyanaz a riport készül.

**6. Titkok:**

- **Hely és jogosultság:** az `ANTHROPIC_API_KEY` és a többi beállítás a `/etc/cri/cri.env` fájlban van, 600-as jogosultsággal. A systemd ezt a fájlt `EnvironmentFile`-ként olvassa.
- **Hol nincs:** a repóban és a GitHubon nincs titok. Ebből következik, hogy automatikus telepítés a GitHubról egyelőre nincs.
- **AI-hívások:** a `CRI_AI_MASK_NAMES` alapértéke marad (a nevek maszkolva). Az ügyfél felé az adatkérő csomag (P2-06) leírja, hogy az AI-értelmezés tényei a Claude API-hoz kerülnek. Ha az ügyfél ezt nem fogadja el, a riport AI-szöveg nélkül készül, ahogy ma kulcs nélkül is (ADR 0017).

**7. Telepítés:**

- **Folyamat:** kézzel, egy repóbeli szkripttel (`tools/deploy/`). Lépései: címkézett verzió letöltése, `uv sync --frozen --group api`, `npm ci && npm run build`, a Chromium telepítése a PDF-hez, a szolgáltatások újraindítása.
- **Feltétel:** csak olyan verzió telepíthető, amelyen a CI zöld.
- **Visszaállás:** az előző címkére.

**8. Napló és frissítés:**

- **Biztonsági frissítések:** automatikusak (`unattended-upgrades`).
- **Napló:** journald, 30 napos megőrzéssel. A naplóba nem kerül ügyféladat, csak feltöltés-azonosító és állapot; ez ma is így van.

**9. Az adat életciklusa:**

- **Törlés:** a megbízás végén, az AVV-ben vállalt határidőn belül. Törlődik az ügyfél munkaterülete; a mentésekből a 30 napos megőrzés végével tűnik el.
- **Napló a törlésről:** minden törlés feljegyzésre kerül (ki, mikor, melyik ügyfél).

**10. Szerződés:** a Hetznerrel adatfeldolgozási szerződést (AVV) kötünk a Hetzner fiókjában; ez az ügyfél-AVV (P2-06) alvállalkozói listájára kerül, az Anthropic mellé.

**11. A Vercel-demó marad, demóadattal.** Valódi ügyféladat soha nem kerül a Vercelre.

**12. Ami nem változik:** üzleti logika, adatfolyam, függőségek. A szerveroldali eszközök (WireGuard, restic, ufw, LUKS) operációsrendszer-csomagok, nem a projekt függőségei. Új Python- vagy npm-csomag nem kell.

## Mérlegelt alternatívák

| Alternatíva | Miért nem |
| --- | --- |
| Nyilvános HTTPS-felület saját bejelentkezéssel | Hitelesítést kellene építeni és karbantartani (jelszókezelés, munkamenet, brute-force védelem); a támadási felület az egész alkalmazás. Két felhasználónál nincs rá szükség. Ügyfélportálhoz később új ADR. |
| Nyilvános HTTPS reverse proxyval (pl. Caddy) és basic authtal | Egyszerű, de a felület az internetről elérhető, a jelszó az egyetlen védelem, és a Metabase saját belépése mellett kettős kezelést ad. |
| Tailscale a WireGuard helyett | Kényelmesebb kulcskezelés, de a koordinációs szolgáltatás amerikai cég kezében van; az önállóan üzemeltetett WireGuard egyszerűbben vállalható az AVV-ben. Ha a kulcskezelés teher lesz, visszatérhetünk rá. |
| Vercel + felhőadatbázis (pl. Supabase) | A CLAUDE.md tiltja; az adat az EU-n kívüli szolgáltatókhoz is kerülne; a DuckDB-alapú motor nem fut serverless környezetben. |
| AWS vagy Azure Frankfurt | Több beállítás és magasabb költség ugyanarra a feladatra; a menedzselt szolgáltatások itt nem adnak érdemi előnyt. |
| Marad a laptop | Nincs mentés, lopás vagy meghibásodás esetén az ügyféladat elvész vagy kiszivárog; az AVV-ben nem vállalható. |
| Docker / Docker Compose | Három folyamathoz egy gépen fölösleges réteg; a systemd elég. Ha több szerver vagy gyakori telepítés lesz, újragondoljuk. |

## Következmények

- **Pozitív:**
  - a valódi ügyféladat németországi, titkosított, mentett szerveren van;
  - nincs nyilvános támadási felület;
  - az alkalmazás kódja nem változik, a „csak `127.0.0.1`” elv megmarad;
  - az EU-s adattárolás eladási érv.
- **Negatív / kockázat:**
  - **Újraindítás:** utána a LUKS-felnyitásig áll a rendszer.
  - **Egy szerver:** nincs magas rendelkezésre állás; belső eszköznél elfogadható, a mentésből egy napon belül visszaállítható.
  - **Kulcsok és üzemeltetés:** a VPN-kulcsok kezelése és a havi visszaállítási próba Ádám feladata.
  - **AI-hívások:** a Claude API-hívások továbbra is az EU-n kívülre mennek (Anthropic); ezt az ügyfél felé ki kell mondani.
- **Mit kell ezért másképp csinálni** (külön feladatok a `phase-2-plan.md`-ben, csak az ADR elfogadása után):
  - **Üzemeltetési leírás:** új `docs/operations.md` (magyarul) – szerver felállítása lépésről lépésre, VPN-kulcs kiadása és visszavonása, LUKS felnyitása, mentés és visszaállítás, telepítés és visszaállás, ügyfél adatának törlése.
  - **Kód és szkriptek:** `tools/deploy/` szkriptek; a Next.js és a Metabase figyelési címe környezeti változóból (ma `127.0.0.1`, a szerveren a VPN-cím). Teszt: az API alapértelmezett címe továbbra is `127.0.0.1`.
  - **Szerződések:** a Hetzner-AVV megkötése; az alvállalkozói lista és az adatbiztonsági leírás a P2-06 csomagban.
  - **CLAUDE.md:** a 2. pont rétegtáblázata kap egy „Üzemeltetés: Hetzner, csak VPN” sort, hivatkozással erre az ADR-re. Ádám jóváhagyásával.

## Megvalósítási megjegyzések (P2-12, 2026-12-04)

- **Pontosítás a 2. ponthoz:** a böngésző ma nem a Next.js-szerveren keresztül, hanem közvetlenül hívja a motor-API-t (`NEXT_PUBLIC_CRI_API_URL`, feltöltés és letöltés is). Ezért a VPN-címen egyetlen folyamat figyel, egy **Caddy** reverse proxy: az `/api/*` kéréseket a `127.0.0.1:8000`-re, minden mást a `127.0.0.1:3000`-re, a Metabase-t a `10.8.0.1:3001` → `127.0.0.1:3001` úton továbbítja. Az API, a felület és a Metabase így mind a `127.0.0.1`-en figyel; a biztonsági kép nem változik (kívülről csak a VPN, azon belül csak a Caddy). A Caddy operációsrendszer-csomag, nem projektfüggőség.
- Fájlok: `tools/deploy/` (Caddyfile, systemd-egységek, `deploy.sh`, `backup.sh`, `unlock.sh`, példa-beállítások titok nélkül); leírás: [`docs/operations.md`](../operations.md); teszt: `tests/unit/test_deploy.py`.
- Valódi szerveren még nem futott; az első felállítás tapasztalatai visszakerülnek a leírásba.
