from datetime import datetime, timezone
from typing import Dict, List
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="Notes Cloud API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


# Временное хранилище в памяти для Шага 1 (на Шаге 2 заменим на Serverless YDB)
NOTES_DB: Dict[str, Note] = {}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/notes", response_model=List[Note])
def list_notes() -> List[Note]:
    return list(NOTES_DB.values())


@app.get("/api/notes/{note_id}", response_model=Note)
def get_note(note_id: str) -> Note:
    note = NOTES_DB.get(note_id)
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@app.post("/api/notes", response_model=Note, status_code=201)
def create_note(payload: NoteCreate) -> Note:
    note_id = str(uuid4())
    note = Note(
        id=note_id,
        title=payload.title.strip(),
        content=payload.content,
        updated_at=now_iso(),
    )
    NOTES_DB[note_id] = note
    return note


@app.put("/api/notes/{note_id}", response_model=Note)
def update_note(note_id: str, payload: NoteUpdate) -> Note:
    existing = NOTES_DB.get(note_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Note not found")

    updated = Note(
        id=existing.id,
        title=payload.title.strip() if payload.title is not None else existing.title,
        content=payload.content if payload.content is not None else existing.content,
        updated_at=now_iso(),
    )
    NOTES_DB[note_id] = updated
    return updated


@app.delete("/api/notes/{note_id}", status_code=204)
def delete_note(note_id: str) -> None:
    if note_id not in NOTES_DB:
        raise HTTPException(status_code=404, detail="Note not found")
    del NOTES_DB[note_id]
