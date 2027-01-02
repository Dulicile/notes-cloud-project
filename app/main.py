import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Dict, List
from uuid import uuid4

import ydb
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


class NoteCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(default="", max_length=10000)


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, max_length=10000)


class Note(BaseModel):
    id: str
    title: str
    content: str
    updated_at: str


YDB_ENDPOINT = os.getenv("YDB_ENDPOINT", "").strip()
YDB_DATABASE = os.getenv("YDB_DATABASE", "").strip()

_driver: ydb.Driver | None = None
_pool: ydb.SessionPool | None = None
_memory_notes: Dict[str, Note] = {}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ydb_enabled() -> bool:
    return bool(YDB_ENDPOINT and YDB_DATABASE)


def _normalize_ydb_endpoint(endpoint: str) -> str:
    ep = endpoint.strip()
    if not ep:
        return ""
    if ep.startswith(("grpc://", "grpcs://")):
        return ep
    return f"grpcs://{ep}"



def _init_ydb() -> None:
    global _driver, _pool
    if not _ydb_enabled():
        return

    driver_config = ydb.DriverConfig(
        endpoint=_normalize_ydb_endpoint(YDB_ENDPOINT),
        database=YDB_DATABASE,
        credentials=ydb.credentials_from_env_variables(),
    )
    driver = ydb.Driver(driver_config=driver_config)
    driver.wait(timeout=10, fail_fast=True)
    pool = ydb.SessionPool(driver)

    def _ensure_table(session: ydb.Session) -> None:
        session.execute_scheme(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id Utf8,
                title Utf8,
                content Utf8,
                updated_at Utf8,
                PRIMARY KEY (id)
            );
            """
        )

    pool.retry_operation_sync(_ensure_table)
    _driver = driver
    _pool = pool


def _close_ydb() -> None:
    global _driver, _pool
    if _pool is not None:
        _pool.stop()
        _pool = None
    if _driver is not None:
        _driver.stop()
        _driver = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _init_ydb()
    try:
        yield
    finally:
        _close_ydb()


app = FastAPI(title="Notes Cloud API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _row_to_note(row) -> Note:
    note_id = row.id.decode("utf-8") if isinstance(row.id, bytes) else str(row.id)
    title = row.title.decode("utf-8") if isinstance(row.title, bytes) else str(row.title)
    content = row.content.decode("utf-8") if isinstance(row.content, bytes) else str(row.content)
    updated_at = (
        row.updated_at.decode("utf-8")
        if isinstance(row.updated_at, bytes)
        else str(row.updated_at)
    )
    return Note(id=note_id, title=title, content=content, updated_at=updated_at)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "storage": "ydb" if _pool is not None else "memory",
    }


@app.get("/api/notes", response_model=List[Note])
def list_notes() -> List[Note]:
    if _pool is None:
        return list(_memory_notes.values())

    def _query(session: ydb.Session):
        query = """
        SELECT id, title, content, updated_at
        FROM notes;
        """
        return session.transaction(ydb.SerializableReadWrite()).execute(
            query, commit_tx=True
        )

    result_sets = _pool.retry_operation_sync(_query)
    if not result_sets or not result_sets[0].rows:
        return []
    return [_row_to_note(r) for r in result_sets[0].rows]


@app.get("/api/notes/{note_id}", response_model=Note)
def get_note(note_id: str) -> Note:
    if _pool is None:
        note = _memory_notes.get(note_id)
        if not note:
            raise HTTPException(status_code=404, detail="Note not found")
        return note

    def _query(session: ydb.Session):
        query = """
        DECLARE $id AS Utf8;
        SELECT id, title, content, updated_at
        FROM notes
        WHERE id = $id;
        """
        prepared = session.prepare(query)
        return session.transaction(ydb.SerializableReadWrite()).execute(
            prepared, {"$id": note_id}, commit_tx=True
        )

    result_sets = _pool.retry_operation_sync(_query)
    if not result_sets or not result_sets[0].rows:
        raise HTTPException(status_code=404, detail="Note not found")
    return _row_to_note(result_sets[0].rows[0])


@app.post("/api/notes", response_model=Note, status_code=201)
def create_note(payload: NoteCreate) -> Note:
    note = Note(
        id=str(uuid4()),
        title=payload.title.strip(),
        content=payload.content,
        updated_at=now_iso(),
    )

    if _pool is None:
        _memory_notes[note.id] = note
        return note

    def _query(session: ydb.Session):
        query = """
        DECLARE $id AS Utf8;
        DECLARE $title AS Utf8;
        DECLARE $content AS Utf8;
        DECLARE $updated_at AS Utf8;
        UPSERT INTO notes (id, title, content, updated_at)
        VALUES ($id, $title, $content, $updated_at);
        """
        prepared = session.prepare(query)
        session.transaction(ydb.SerializableReadWrite()).execute(
            prepared,
            {
                "$id": note.id,
                "$title": note.title,
                "$content": note.content,
                "$updated_at": note.updated_at,
            },
            commit_tx=True,
        )

    _pool.retry_operation_sync(_query)
    return note


@app.put("/api/notes/{note_id}", response_model=Note)
def update_note(note_id: str, payload: NoteUpdate) -> Note:
    existing = get_note(note_id)
    updated = Note(
        id=existing.id,
        title=payload.title.strip() if payload.title is not None else existing.title,
        content=payload.content if payload.content is not None else existing.content,
        updated_at=now_iso(),
    )

    if _pool is None:
        _memory_notes[note_id] = updated
        return updated

    def _query(session: ydb.Session):
        query = """
        DECLARE $id AS Utf8;
        DECLARE $title AS Utf8;
        DECLARE $content AS Utf8;
        DECLARE $updated_at AS Utf8;
        UPSERT INTO notes (id, title, content, updated_at)
        VALUES ($id, $title, $content, $updated_at);
        """
        prepared = session.prepare(query)
        session.transaction(ydb.SerializableReadWrite()).execute(
            prepared,
            {
                "$id": updated.id,
                "$title": updated.title,
                "$content": updated.content,
                "$updated_at": updated.updated_at,
            },
            commit_tx=True,
        )

    _pool.retry_operation_sync(_query)
    return updated


@app.delete("/api/notes/{note_id}", status_code=204)
def delete_note(note_id: str) -> None:
    if _pool is None:
        if note_id not in _memory_notes:
            raise HTTPException(status_code=404, detail="Note not found")
        del _memory_notes[note_id]
        return

    _ = get_note(note_id)

    def _query(session: ydb.Session):
        query = """
        DECLARE $id AS Utf8;
        DELETE FROM notes
        WHERE id = $id;
        """
        prepared = session.prepare(query)
        session.transaction(ydb.SerializableReadWrite()).execute(
            prepared, {"$id": note_id}, commit_tx=True
        )

    _pool.retry_operation_sync(_query)
