# Minta: ügyfélformátum (kitalált adat)

Az aranyadatkészlet (`data/golden/`) úgy, ahogy egy német ERP exportálná: saját oszlopnevek, `dd.mm.yyyy` dátum, tizedesvessző, `RE`/`GS` bizonylatkód, pontosvesszős CSV Windows-1252 kódolással, és egy Excel-munkafüzet saját munkalapnevekkel (`Artikelstamm`, `Kunden`).

A hozzárendelés kipróbálására: az Adatimport oldalon (motor módban) válaszd ki mind a hét fájlt. A rendszer javasolja a hozzárendelést; a bizonylatkódoknál add meg: `RE` → `invoice`, `GS` → `credit_note`. Feldolgozás után az eredmény ugyanaz, mint a sablonformátumú aranyadatból (ezt a `tests/workspace/test_mapping.py` ellenőrzi).

A fájlokat a `tests/workspace/test_mapping.py` `write_client_files` függvénye állítja elő.
