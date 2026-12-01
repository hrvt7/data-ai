"""FastAPI application: clients, uploads, processing, quality and analysis views."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

import cri
from cri import db
from cri.views import (
    activity_view,
    dataset_view,
    quality_view,
    read_quality,
    template_view,
    upload_view,
)
from cri.workspace.catalog import Workspace, WorkspaceError, WorkspaceNotFoundError
from cri.workspace.pipeline import DATABASE_NAME, process_upload

__all__ = ["DEFAULT_ORIGINS", "create_app"]

#: Browser origins allowed by default: the local Next.js dev and production server.
DEFAULT_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")
DATASET_FILE = "dataset.json"
#: Bump when the dataset view gains or changes fields, so cached files are rebuilt.
VIEWS_VERSION = 3


class ClientIn(BaseModel):
    """Request body for creating a client."""

    name: str
    country: str | None = None
    note: str | None = None


def _client_view(client: dict) -> dict:
    return {
        "client_id": client["client_id"],
        "name": client["name"],
        "country": client["country"],
        "note": client["note"],
        "created_at": client["created_at"].isoformat(),
        "upload_count": client["upload_count"],
        "ready_count": client["ready_count"],
        "last_upload_at": (
            client["last_upload_at"].isoformat() if client["last_upload_at"] else None
        ),
    }


def _upload_full(upload: dict) -> dict:
    return upload_view(upload) | {
        "client_id": upload["client_id"],
        "client_name": upload["client_name"],
    }


def create_app(
    workspace: Workspace | None = None, origins: tuple[str, ...] | None = None
) -> FastAPI:
    """Build the API on a workspace (default: ``CRI_WORKSPACE`` or ``./workspace``)."""
    ws = workspace or Workspace(Path(os.environ.get("CRI_WORKSPACE", "workspace")))
    if origins is None:
        extra = os.environ.get("CRI_ALLOWED_ORIGINS", "")
        origins = DEFAULT_ORIGINS + tuple(o.strip() for o in extra.split(",") if o.strip())

    app = FastAPI(title="CRI API", version=cri.__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(origins),
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.exception_handler(WorkspaceNotFoundError)
    async def _not_found(_: Request, error: WorkspaceNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @app.exception_handler(WorkspaceError)
    async def _bad_request(_: Request, error: WorkspaceError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(error)})

    def ready_folder(upload_id: str) -> tuple[dict, Path]:
        upload = ws.get_upload(upload_id)
        if upload["status"] != "ready":
            raise HTTPException(
                409,
                f"A(z) {upload_id} feltöltés állapota „{upload['status']}”; elemzés csak "
                "hibátlanul feldolgozott adaton fut (ADR 0011).",
            )
        return upload, ws.upload_dir(upload["client_id"], upload_id)

    @app.get("/api/health")
    def health() -> dict:
        """Liveness check with the engine version."""
        return {"status": "ok", "version": cri.__version__}

    @app.get("/api/template")
    def template() -> dict:
        """The CRI upload template (tables and columns)."""
        return template_view()

    @app.get("/api/clients")
    def list_clients() -> list[dict]:
        """All clients with upload counts."""
        return [_client_view(c) for c in ws.list_clients()]

    @app.post("/api/clients", status_code=201)
    def create_client(body: ClientIn) -> dict:
        """Create a client."""
        return _client_view(ws.create_client(body.name, body.country, body.note))

    @app.get("/api/uploads")
    def list_uploads(client_id: str | None = None) -> list[dict]:
        """Uploads, newest first, optionally for one client."""
        if client_id:
            ws.get_client(client_id)
        return [_upload_full(u) for u in ws.list_uploads(client_id)]

    @app.post("/api/clients/{client_id}/uploads", status_code=201)
    async def create_upload(
        client_id: str,
        files: Annotated[list[UploadFile], File()],
        label: Annotated[str | None, Form()] = None,
    ) -> dict:
        """Store CRI template files unchanged (status ``uploaded``); processing is separate."""
        contents = [(f.filename or "", await f.read()) for f in files]
        return _upload_full(ws.create_upload(client_id, contents, label=label))

    @app.get("/api/uploads/{upload_id}")
    def get_upload(upload_id: str) -> dict:
        """One upload with its files."""
        upload = ws.get_upload(upload_id)
        return _upload_full(upload) | {"files": upload["files"]}

    @app.post("/api/uploads/{upload_id}/process")
    def process(upload_id: str) -> dict:
        """Run the engine pipeline (read → raw → quality → core) synchronously."""
        return _upload_full(process_upload(ws, upload_id))

    @app.get("/api/uploads/{upload_id}/events")
    def events(upload_id: str) -> list[dict]:
        """Processing log of an upload."""
        upload = ws.get_upload(upload_id)
        return activity_view(ws.events(upload_id), upload)

    @app.get("/api/uploads/{upload_id}/quality")
    def quality(upload_id: str) -> dict:
        """Quality findings of a processed upload."""
        upload = ws.get_upload(upload_id)
        folder = ws.upload_dir(upload["client_id"], upload_id)
        if not (folder / "quality.json").exists():
            raise HTTPException(
                409, f"A(z) {upload_id} feltöltésnek még nincs minőségellenőrzési eredménye."
            )
        return quality_view(read_quality(folder), upload)

    @app.get("/api/uploads/{upload_id}/dataset")
    def dataset(upload_id: str) -> dict:
        """Analysis views (waterfall cube, profitability, PVM bridges) of a ready upload.

        Computed once by the engine and kept next to the upload, since a processed
        upload never changes.
        """
        upload, folder = ready_folder(upload_id)
        cached = folder / DATASET_FILE
        if cached.exists():
            payload = json.loads(cached.read_text("utf-8"))
            if payload.get("views_version") == VIEWS_VERSION:
                return payload
        con = db.connect(folder / DATABASE_NAME, read_only=True)
        try:
            payload = dataset_view(con) | {
                "upload": _upload_full(upload),
                "code_version": cri.__version__,
                "views_version": VIEWS_VERSION,
            }
        finally:
            con.close()
        cached.write_text(json.dumps(payload, ensure_ascii=False, default=str), "utf-8")
        return payload

    @app.get("/api/current")
    def current() -> dict:
        """The newest ready upload (what the frontend analyses by default), or none."""
        ready = [u for u in ws.list_uploads() if u["status"] == "ready"]
        return {"upload": _upload_full(ready[0]) if ready else None}

    return app
