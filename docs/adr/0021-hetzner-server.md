# ADR 0021 – Éles üzem Hetzner Cloud szerveren, egy HTTPS-címen, belépéssel

- **Állapot:** Elfogadva (Ádám, 2026-12-04: „legyen a hetzner”)
- **Dátum:** 2026-12-04
- **Döntéshozók:** Ádám (jóváhagyás), Claude Code (javaslat és megvalósítás)

## Kontextus

A Vercelen csak a felület fut mintaadattal; a motor eddig csak Ádám gépén futott (`127.0.0.1`). Élesben importálni csak úgy lehet, ha a motor is elérhető egy szerveren, és ügyféladat csak bejelentkezés mögött kerülhet a netre. A Vercel szerver nélküli függvényei nem tárolnak fájlt két hívás között, a motor pedig ügyfelenkénti DuckDB-fájlokra épül (CLAUDE.md), PDF-hez Chromiumot használ, és egy nagy feltöltés 1–2 percig fut. A Supabase Postgresre költözés a motor átírását jelentené.

## Döntés

1. **Egy Hetzner Cloud szerver** Németországban (alapértelmezés: Falkenstein, `fsn1`), Ubuntu 24.04. A motor, a felület és a Caddy HTTPS-proxy ugyanazon a gépen fut; a motor és a felület csak a `127.0.0.1` címen figyel.
2. **Egy HTTPS-cím, minden belépéshez kötve.** A Caddy automatikus Let's Encrypt-tanúsítvánnyal szolgál ki; a `/api/*` kérések a motorhoz, a többi a felülethez megy. Belépés: két felhasználó (Ádám, Fruzsina) jelszóval (HTTP Basic, bcrypt-hash a szerveren). Domain hiányában a cím `<ip>.sslip.io`; saját domain később egy sorral átállítható.
3. **A felület ugyanazon a címen éri el a motort:** a böngésző `NEXT_PUBLIC_CRI_API_URL=/` értékkel relatív `/api` hívásokat küld, a szerveroldali renderelés a `CRI_API_INTERNAL_URL=http://127.0.0.1:8000` címet használja.
4. **Titkok csak Ádám gépén és a szerveren:** a Hetzner API-kulcs, az SSH-kulcs és a jelszavak a `~/.config/cri` mappában (csak a felhasználó olvashatja); az AI-kulcs fájlból fájlba kerül a szerverre (`/srv/cri/engine.env`, 600). Semmi nem kerül a repóba vagy a chatbe.
5. **Telepítés:** `deploy/hetzner/cri-server.sh` (`plan`, `create`, `deploy`, `status`). A kód a jóváhagyott `main` commitból kerül fel (`git archive`), a szerver nem fér hozzá a GitHubhoz.
6. **Védelem:** csak a 22, 80, 443-as port nyitott (Hetzner-tűzfal és ufw), SSH csak kulccsal, automatikus biztonsági frissítések, fail2ban; a szolgáltatások saját, bejelentkezésre nem alkalmas felhasználóval, írásvédett rendszerrel futnak.
7. **A Vercel marad** a mintaadatos bemutató-felületnek.

## Következmények

- Új futási költség: a szerver havidíja (a létrehozás előtt Ádám jóváhagyja a típust és az árat).
- A HTTP Basic belépés két belső felhasználóig elfogadható; harmadik felhasználótól valódi bejelentkezés kell (pl. Supabase Auth), ez külön döntés.
- Mentés és törlési szabály (titkosított, ügyfélnek bemutatható) még hiányzik; a következő lépés.
