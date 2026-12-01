"""Workspace and catalog (ADR 0011): clients, uploads and the processing log.

Layout::

    <root>/
    ├─ catalog.duckdb                       clients, uploads, files, events (metadata only)
    └─ clients/<client_id>/uploads/<upload_id>/
         ├─ files/<original file names>     the uploaded files, unchanged
         ├─ cri.duckdb                      raw, core, gold built from this upload
         ├─ quality.json, quality.md        quality findings
         └─ manifest.json                   what was processed, with which code

Client data never shares a database: every upload has its own ``cri.duckdb``. The
catalog is written by one process (the API) at a time; a lock serialises writers.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import duckdb

__all__ = [
    "MAPPING_FILE",
    "MAX_FILE_BYTES",
    "UPLOAD_STATUSES",
    "Workspace",
    "WorkspaceError",
    "WorkspaceNotFoundError",
]

MAX_FILE_BYTES = 200 * 1024 * 1024
#: Confirmed client-format mapping, stored with an upload and per client (ADR 0013).
MAPPING_FILE = "mapping.json"
ALLOWED_SUFFIXES = (".csv", ".xlsx")
UPLOAD_STATUSES = ("uploaded", "processing", "ready", "quality_failed", "failed")
_SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    client_id   VARCHAR PRIMARY KEY,
    name        VARCHAR NOT NULL,
    country     VARCHAR,
    note        VARCHAR,
    created_at  TIMESTAMP NOT NULL
);
CREATE TABLE IF NOT EXISTS uploads (
    upload_id      VARCHAR PRIMARY KEY,
    client_id      VARCHAR NOT NULL,
    label          VARCHAR,
    status         VARCHAR NOT NULL,
    message        VARCHAR,
    created_at     TIMESTAMP NOT NULL,
    processed_at   TIMESTAMP,
    row_counts     VARCHAR,
    finding_count  INTEGER,
    run_id         VARCHAR
);
CREATE TABLE IF NOT EXISTS upload_files (
    upload_id   VARCHAR NOT NULL,
    file_name   VARCHAR NOT NULL,
    size_bytes  BIGINT NOT NULL,
    sha256      VARCHAR NOT NULL,
    PRIMARY KEY (upload_id, file_name)
);
CREATE TABLE IF NOT EXISTS events (
    upload_id  VARCHAR NOT NULL,
    seq        INTEGER NOT NULL,
    logged_at  TIMESTAMP NOT NULL,
    level      VARCHAR NOT NULL,
    step       VARCHAR NOT NULL,
    message    VARCHAR NOT NULL,
    PRIMARY KEY (upload_id, seq)
);
"""
_SAFE_NAME = re.compile(r"^[\w .()\-]+$")


class WorkspaceError(ValueError):
    """A request the workspace cannot fulfil; the message is Hungarian, for the user."""


class WorkspaceNotFoundError(WorkspaceError):
    """The requested client or upload does not exist."""


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


class Workspace:
    """Access to one workspace folder. Thread-safe within one process."""

    def __init__(self, root: str | Path, clock: Callable[[], datetime] = _utc_now) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self._lock = threading.RLock()
        self._client_locks: dict[str, threading.Lock] = {}
        with self._con() as con:
            con.execute(_SCHEMA)

    # ------------------------------------------------------------------ plumbing

    @contextmanager
    def _con(self) -> Iterator[duckdb.DuckDBPyConnection]:
        with self._lock:
            con = duckdb.connect(str(self.root / "catalog.duckdb"))
            try:
                yield con
            finally:
                con.close()

    @staticmethod
    def _rows(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> list[dict]:
        cursor = con.execute(sql, params or [])
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    def _next_id(self, con: duckdb.DuckDBPyConnection, table: str, column: str, prefix: str) -> str:
        last = con.execute(f"SELECT max({column}) FROM {table}").fetchone()[0]
        number = int(last.split("-")[1]) + 1 if last else 1
        return f"{prefix}-{number:05d}"

    def client_lock(self, client_id: str) -> threading.Lock:
        """One processing job per client at a time (one writer per DuckDB file)."""
        with self._lock:
            return self._client_locks.setdefault(client_id, threading.Lock())

    # ------------------------------------------------------------------ clients

    def create_client(self, name: str, country: str | None = None, note: str | None = None) -> dict:
        """Create a client; names are unique (case-insensitive)."""
        name = name.strip()
        if not name:
            raise WorkspaceError("Az ügyfél neve nem lehet üres.")
        if country is not None and country.strip() and not re.fullmatch(r"[A-Z]{2}", country):
            raise WorkspaceError("Az országkód két nagybetű legyen (például AT).")
        with self._con() as con:
            taken = con.execute(
                "SELECT count(*) FROM clients WHERE lower(name) = lower(?)", [name]
            ).fetchone()[0]
            if taken:
                raise WorkspaceError(f"Már van ilyen nevű ügyfél: {name}.")
            client_id = self._next_id(con, "clients", "client_id", "cl")
            con.execute(
                "INSERT INTO clients VALUES (?, ?, ?, ?, ?)",
                [client_id, name, country or None, note or None, self.clock()],
            )
            (self.root / "clients" / client_id / "uploads").mkdir(parents=True, exist_ok=True)
        return self.get_client(client_id)

    def list_clients(self) -> list[dict]:
        with self._con() as con:
            return self._rows(
                con,
                """
                SELECT c.*,
                       count(u.upload_id) AS upload_count,
                       count(u.upload_id) FILTER (WHERE u.status = 'ready') AS ready_count,
                       max(u.created_at) AS last_upload_at
                FROM clients AS c LEFT JOIN uploads AS u USING (client_id)
                GROUP BY ALL ORDER BY c.client_id
                """,
            )

    def get_client(self, client_id: str) -> dict:
        clients = [c for c in self.list_clients() if c["client_id"] == client_id]
        if not clients:
            raise WorkspaceNotFoundError(f"Nincs ilyen ügyfél: {client_id}.")
        return clients[0]

    # ------------------------------------------------------------------ uploads

    def create_upload(
        self,
        client_id: str,
        files: list[tuple[str, bytes]],
        label: str | None = None,
        mapping: dict | None = None,
    ) -> dict:
        """Store uploaded files unchanged and register the upload (status ``uploaded``).

        With ``mapping`` (client format → template, ADR 0013) the mapping is stored next
        to the files, used when processing, and saved as the client's mapping for reuse.
        """
        self.get_client(client_id)
        if not files:
            raise WorkspaceError("Nincs feltöltött fájl.")
        names = [Path(name).name for name, _ in files]
        for (original, content), name in zip(files, names, strict=True):
            if name != original or not _SAFE_NAME.match(name):
                raise WorkspaceError(
                    f"Nem engedélyezett fájlnév: {original}. Csak betű, szám, szóköz, pont, "
                    "kötőjel, aláhúzás és zárójel lehet benne."
                )
            if not name.lower().endswith(ALLOWED_SUFFIXES):
                raise WorkspaceError(
                    f"{name}: nem támogatott fájltípus. A CRI-sablon CSV- (.csv) vagy "
                    "Excel- (.xlsx) fájlt fogad."
                )
            if not content:
                raise WorkspaceError(f"{name}: üres fájl.")
            if len(content) > MAX_FILE_BYTES:
                raise WorkspaceError(f"{name}: túl nagy fájl (legfeljebb 200 MB).")
        if len(set(n.lower() for n in names)) != len(names):
            raise WorkspaceError("Két feltöltött fájlnak ugyanaz a neve.")
        with self._con() as con:
            upload_id = self._next_id(con, "uploads", "upload_id", "up")
            folder = self.upload_dir(client_id, upload_id) / "files"
            folder.mkdir(parents=True)
            if mapping is not None:
                text = json.dumps(mapping, ensure_ascii=False, indent=1, sort_keys=True)
                (folder.parent / MAPPING_FILE).write_text(text, "utf-8")
                (self.root / "clients" / client_id / MAPPING_FILE).write_text(text, "utf-8")
            for name, (_, content) in zip(names, files, strict=True):
                (folder / name).write_bytes(content)
                con.execute(
                    "INSERT INTO upload_files VALUES (?, ?, ?, ?)",
                    [upload_id, name, len(content), hashlib.sha256(content).hexdigest()],
                )
            con.execute(
                "INSERT INTO uploads (upload_id, client_id, label, status, created_at) "
                "VALUES (?, ?, ?, 'uploaded', ?)",
                [upload_id, client_id, label or None, self.clock()],
            )
        self.log(upload_id, "info", "upload", f"{len(files)} fájl feltöltve.")
        return self.get_upload(upload_id)

    def client_mapping(self, client_id: str) -> dict | None:
        """The client's last confirmed mapping, or None."""
        self.get_client(client_id)
        path = self.root / "clients" / client_id / MAPPING_FILE
        return json.loads(path.read_text("utf-8")) if path.exists() else None

    def upload_dir(self, client_id: str, upload_id: str) -> Path:
        return self.root / "clients" / client_id / "uploads" / upload_id

    def list_uploads(self, client_id: str | None = None) -> list[dict]:
        with self._con() as con:
            where, params = ("WHERE u.client_id = ?", [client_id]) if client_id else ("", [])
            uploads = self._rows(
                con,
                f"""
                SELECT u.*, c.name AS client_name,
                       (SELECT count(*) FROM upload_files f WHERE f.upload_id = u.upload_id)
                           AS file_count,
                       (SELECT sum(size_bytes) FROM upload_files f
                        WHERE f.upload_id = u.upload_id) AS size_bytes
                FROM uploads AS u JOIN clients AS c USING (client_id)
                {where} ORDER BY u.upload_id DESC
                """,
                params,
            )
        for upload in uploads:
            upload["row_counts"] = (
                json.loads(upload["row_counts"]) if upload["row_counts"] else None
            )
        return uploads

    def get_upload(self, upload_id: str) -> dict:
        uploads = [u for u in self.list_uploads() if u["upload_id"] == upload_id]
        if not uploads:
            raise WorkspaceNotFoundError(f"Nincs ilyen feltöltés: {upload_id}.")
        upload = uploads[0]
        with self._con() as con:
            upload["files"] = self._rows(
                con,
                "SELECT file_name, size_bytes, sha256 FROM upload_files "
                "WHERE upload_id = ? ORDER BY file_name",
                [upload_id],
            )
        return upload

    def upload_files(self, upload_id: str) -> list[Path]:
        upload = self.get_upload(upload_id)
        folder = self.upload_dir(upload["client_id"], upload_id) / "files"
        return [folder / f["file_name"] for f in upload["files"]]

    def set_status(
        self, upload_id: str, status: str, message: str | None = None, **fields: object
    ) -> None:
        """Change the processing status; ``fields`` may set row_counts, finding_count, run_id."""
        if status not in UPLOAD_STATUSES:
            raise ValueError(f"Unknown status: {status}")
        values: dict[str, object] = {"status": status, "message": message}
        if status in ("ready", "quality_failed", "failed"):
            values["processed_at"] = self.clock()
        for key, value in fields.items():
            if key not in ("row_counts", "finding_count", "run_id"):
                raise ValueError(f"Unknown field: {key}")
            values[key] = json.dumps(value, sort_keys=True) if key == "row_counts" else value
        assignments = ", ".join(f"{k} = ?" for k in values)
        with self._con() as con:
            con.execute(
                f"UPDATE uploads SET {assignments} WHERE upload_id = ?",
                [*values.values(), upload_id],
            )

    # ------------------------------------------------------------------ processing log

    def log(self, upload_id: str, level: str, step: str, message: str) -> None:
        """Append to the processing log of an upload (``info``, ``warning`` or ``error``)."""
        with self._con() as con:
            seq = con.execute(
                "SELECT coalesce(max(seq), 0) + 1 FROM events WHERE upload_id = ?", [upload_id]
            ).fetchone()[0]
            con.execute(
                "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)",
                [upload_id, seq, self.clock(), level, step, message],
            )

    def events(self, upload_id: str) -> list[dict]:
        with self._con() as con:
            return self._rows(
                con,
                "SELECT seq, logged_at, level, step, message FROM events "
                "WHERE upload_id = ? ORDER BY seq",
                [upload_id],
            )

    # ------------------------------------------------------------------ overview

    def summary(self) -> dict:
        """Counts for the overview page."""
        with self._con() as con:
            row = con.execute(
                """
                SELECT (SELECT count(*) FROM clients),
                       (SELECT count(*) FROM uploads),
                       (SELECT count(*) FROM uploads WHERE status = 'ready'),
                       (SELECT count(*) FROM uploads WHERE status = 'quality_failed'),
                       (SELECT count(*) FROM uploads WHERE status = 'failed'),
                       (SELECT coalesce(sum(finding_count), 0) FROM uploads)
                """
            ).fetchone()
        keys = ("clients", "uploads", "ready", "quality_failed", "failed", "findings")
        return dict(zip(keys, row, strict=True))
