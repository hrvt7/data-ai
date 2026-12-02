"""Configure a fresh local Metabase for CRI (ADR 0019); standard library only.

Creates the admin user (password stored in .local/admin.txt, chmod 600), adds the
DuckDB catalog read-only, and builds a starter dashboard. Safe to run again: an
existing setup, database or dashboard is reused. The questions only sum or list
measures the engine already computed; no business formula lives in Metabase.
"""

from __future__ import annotations

import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL = HERE / ".local"
CREDENTIALS = LOCAL / "admin.txt"
EMAIL = "admin@cri.local"
DATABASE_NAME = "CRI – elemzési táblák"
DASHBOARD_NAME = "CRI – áttekintés"

QUESTIONS: list[tuple[str, str, str, int]] = [
    (
        "Fedezet vevőnként (EUR)",
        "bar",
        """SELECT c.customer_name AS vevo, SUM(w.contribution_eur) AS fedezet_eur
FROM gold_price_waterfall AS w
JOIN dim_customer AS c USING (customer_id)
GROUP BY c.customer_name
ORDER BY fedezet_eur""",
        12,
    ),
    (
        "Nettó-nettó árbevétel havonta (EUR)",
        "line",
        """SELECT month AS honap, SUM(net_net_eur) AS netto_netto_eur
FROM gold_price_waterfall
GROUP BY month
ORDER BY month""",
        12,
    ),
    (
        "Visszanyerhető fedezet emelőnként (EUR/év)",
        "table",
        """SELECT lever AS emelo, scope AS kor, annual_eur AS eves_eur
FROM gold_opportunity
ORDER BY annual_eur DESC""",
        12,
    ),
    (
        "Akciók eredménye",
        "table",
        """SELECT p.promo_id AS akcio, c.customer_name AS vevo, p.sku_id AS termek,
       p.start_date AS kezdet, p.incremental_contribution_eur AS tobblet_fedezet_eur,
       p.roi, p.paid_off AS megterult
FROM gold_promotions AS p
JOIN dim_customer AS c USING (customer_id)
WHERE p.evaluable
ORDER BY p.incremental_contribution_eur""",
        24,
    ),
]


def call(base: str, method: str, path: str, body: dict | None = None, session: str = "") -> dict:
    """Send one JSON request to the Metabase API and return the decoded answer."""
    request = urllib.request.Request(
        base + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            **({"X-Metabase-Session": session} if session else {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read()
    except urllib.error.HTTPError as error:
        raise SystemExit(
            f"Metabase API hiba ({method} {path}): {error.code} {error.read()[:300]!r}"
        ) from error
    return json.loads(raw) if raw.strip() else {}


def wait_until_up(base: str) -> None:
    """Wait for Metabase to finish starting (first start takes a minute)."""
    for _ in range(180):
        try:
            if call(base, "GET", "/api/health").get("status") == "ok":
                return
        except (OSError, SystemExit):
            pass
        time.sleep(2)
    raise SystemExit("A Metabase nem indult el 6 perc alatt.")


def login(base: str) -> str:
    """Create the admin on first run, otherwise sign in with the stored password."""
    token = call(base, "GET", "/api/session/properties").get("setup-token")
    if token and not CREDENTIALS.exists():
        password = secrets.token_urlsafe(18)
        CREDENTIALS.write_text(f"Metabase: {EMAIL}\nJelszó: {password}\n", "utf-8")
        os.chmod(CREDENTIALS, 0o600)
        answer = call(
            base,
            "POST",
            "/api/setup",
            {
                "token": token,
                "user": {
                    "first_name": "CRI",
                    "last_name": "Admin",
                    "email": EMAIL,
                    "password": password,
                },
                "prefs": {"site_name": "CRI", "site_locale": "hu", "allow_tracking": False},
            },
        )
        return answer["id"]
    password = CREDENTIALS.read_text("utf-8").splitlines()[1].split(": ", 1)[1]
    return call(base, "POST", "/api/session", {"username": EMAIL, "password": password})["id"]


def ensure_database(base: str, session: str, catalog: Path) -> int:
    """Add the DuckDB catalog read-only (or reuse it) and sync its tables."""
    listed = call(base, "GET", "/api/database", session=session)
    for database in listed.get("data", listed if isinstance(listed, list) else []):
        if database.get("name") == DATABASE_NAME:
            return database["id"]
    created = call(
        base,
        "POST",
        "/api/database",
        {
            "engine": "duckdb",
            "name": DATABASE_NAME,
            "details": {"database_file": str(catalog), "read_only": True},
        },
        session=session,
    )
    call(base, "POST", f"/api/database/{created['id']}/sync_schema", {}, session=session)
    return created["id"]


def ensure_dashboard(base: str, session: str, database_id: int) -> int:
    """Create the starter dashboard with its questions, unless it exists."""
    for dashboard in call(base, "GET", "/api/dashboard", session=session):
        if dashboard.get("name") == DASHBOARD_NAME:
            return dashboard["id"]
    dashboard = call(base, "POST", "/api/dashboard", {"name": DASHBOARD_NAME}, session=session)
    cards, row = [], 0
    for index, (name, display, sql, width) in enumerate(QUESTIONS):
        card = call(
            base,
            "POST",
            "/api/card",
            {
                "name": name,
                "display": display,
                "visualization_settings": {},
                "dataset_query": {
                    "type": "native",
                    "native": {"query": sql},
                    "database": database_id,
                },
            },
            session=session,
        )
        col = 0 if width == 24 or index % 2 == 0 else 12
        cards.append(
            {
                "id": -(index + 1),
                "card_id": card["id"],
                "row": row,
                "col": col,
                "size_x": width,
                "size_y": 6,
            }
        )
        if width == 24 or col == 12:
            row += 6
    call(base, "PUT", f"/api/dashboard/{dashboard['id']}", {"dashcards": cards}, session=session)
    return dashboard["id"]


def main() -> None:
    """Run the setup against http://127.0.0.1:<port>."""
    port = sys.argv[1] if len(sys.argv) > 1 else "3001"
    base = f"http://127.0.0.1:{port}"
    catalog = LOCAL / "catalog.duckdb"
    if not catalog.exists():
        raise SystemExit("Nincs katalógus: előbb futtasd a tools/metabase/setup.sh-t.")
    wait_until_up(base)
    session = login(base)
    database_id = ensure_database(base, session, catalog)
    dashboard_id = ensure_dashboard(base, session, database_id)
    print(f"Kész: {base}/dashboard/{dashboard_id}  (belépés: {CREDENTIALS})")


if __name__ == "__main__":
    main()
