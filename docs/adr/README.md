# Döntési feljegyzések (ADR)

Minden olyan döntés ide kerül, amely architektúrát, függőséget vagy adatkezelési szabályt érint. Új ADR a `0000-template.md` másolásával, a következő sorszámmal készül. Elfogadott ADR-t nem írunk át: ha a döntés változik, új ADR készül, és a régi állapota „Felváltva” lesz.

| ADR | Cím | Állapot |
| --- | --- | --- |
| [0001](0001-duckdb-core-engine.md) | DuckDB a számítómotor, projektenként egy adatbázisfájl | Elfogadva |
| [0002](0002-pandas-3.md) | pandas 3.x a Python-adatkezeléshez és a tanuláshoz | Elfogadva |
| [0003](0003-parquet-to-power-bi.md) | Parquet-átadás a Power BI felé, üzleti logika nélkül a DAX-ban | Elfogadva, a T13 próbának kell igazolnia |
| [0004](0004-no-ai-in-calculations.md) | Az AI nem számol: minden szám determinisztikus kódból jön | Elfogadva |
| [0005](0005-uv-python-313.md) | uv és Python 3.13, rögzített függőségekkel | Elfogadva |
| [0006](0006-lessons-markdown-source.md) | A leckék forrása Markdown, a notebook generált | Elfogadva |
| [0007](0007-data-handling-rules.md) | Adatkezelési alapszabályok: listaár, nyers réteg, pénznem, jóváírás | Elfogadva |
| [0008](0008-numpy-direct-dependency.md) | numpy közvetlen függőségként a szimulátor véletlengenerátorához | Elfogadva |
| [0009](0009-pyyaml-for-lesson-files.md) | PyYAML a lecke- és haladásfájlokhoz | Elfogadva |
| [0010](0010-web-app-and-api.md) | Helyi webalkalmazás (Next.js) és vékony API (FastAPI) a Python-motor előtt | Elfogadva |
| [0011](0011-workspace-and-processing-rules.md) | Munkaterület ügyfelenként és ideiglenes feldolgozási szabály | Elfogadva; a feldolgozási szabályt felváltotta az ADR 0021 |
| [0012](0012-frontend-vercel-demo-adapter.md) | Webes felület a `frontend/` mappában, Vercel, adatforrás-adapter | Elfogadva |
| [0013](0013-client-format-mapping.md) | Ügyfélformátum hozzárendelése a CRI-sablonhoz | Javasolt |
| [0014](0014-pdf-report-reportlab.md) | PDF-riport ReportLabbal, beágyazott IBM Plex betűkkel | Elfogadva |
| [0015](0015-opportunity-sizing.md) | Lehetőség-becslés a motorban | Elfogadva |
| [0016](0016-premium-report-html-chromium.md) | Prémium fekvő riport HTML-ből, Chromiummal | Elfogadva |
| [0017](0017-ai-interpretation.md) | AI-értelmezés Claude-dal, számellenőrzéssel és jóváhagyással | Elfogadva |
| [0018](0018-commercial-pulse.md) | Commercial Pulse havi követő riport | Elfogadva |
| [0019](0019-metabase.md) | Metabase önkiszolgáló elemzéshez, Parquet-táblákon | Elfogadva |
| [0020](0020-ui-style-panxo.md) | A felület stílusa: Panxo-referencia, Mona Sans és Inter | Elfogadva |
| [0021](0021-quality-severity-and-quarantine.md) | Súlyossági szintek és karantén a minőségi hibákra | Elfogadva; Fruzsina szakmai átnézése hátravan |
| [0022](0022-hetzner-hosting.md) | Üzemeltetés Hetzner-szerveren, csak VPN-en keresztül | Elfogadva |
