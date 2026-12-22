"""Chunked PostgreSQL media storage for hosts with an ephemeral filesystem."""

from collections.abc import Iterator
from pathlib import Path

from config import settings
from db import SessionLocal
from models import MediaChunk
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

CHUNK_SIZE = 1024 * 1024


def database_storage() -> bool:
    return settings.media_storage == "database"


def remove_media(db: Session, *keys: str | None) -> None:
    if database_storage():
        valid_keys = [key for key in keys if key]
        if valid_keys:
            db.execute(delete(MediaChunk).where(MediaChunk.key.in_(valid_keys)))


def store_file(db: Session, key: str, path: Path) -> None:
    if not database_storage():
        return
    remove_media(db, key)
    with path.open("rb") as source:
        part = 0
        while data := source.read(CHUNK_SIZE):
            db.add(MediaChunk(key=key, part=part, data=data))
            part += 1
            if part % 16 == 0:
                db.flush()


def media_exists(db: Session, key: str) -> bool:
    return db.scalar(select(MediaChunk.part).where(MediaChunk.key == key, MediaChunk.part == 0)) is not None


def media_size(db: Session, key: str) -> int:
    from sqlalchemy import func

    return db.scalar(select(func.sum(func.octet_length(MediaChunk.data))).where(MediaChunk.key == key)) or 0


def read_media(key: str, start: int, length: int) -> Iterator[bytes]:
    if length <= 0:
        return
    first = start // CHUNK_SIZE
    last = (start + length - 1) // CHUNK_SIZE
    with SessionLocal() as db:
        rows = db.execute(select(MediaChunk.part, MediaChunk.data).where(
            MediaChunk.key == key, MediaChunk.part.between(first, last),
        ).order_by(MediaChunk.part).execution_options(yield_per=1))
        remaining = length
        for part, data in rows:
            offset = start % CHUNK_SIZE if part == first else 0
            chunk = data[offset:offset + remaining]
            remaining -= len(chunk)
            if chunk:
                yield chunk
