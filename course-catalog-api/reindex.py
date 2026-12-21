"""Refresh missing or stale course embeddings without changing course records."""

import logging

from db import SessionLocal
from embeddings import content, content_hash
from fastapi import HTTPException
from main import _embed_text, _embedding_model_name
from models import Course, CourseEmbedding
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("course_catalog.reindex")


def main() -> int:
    updated = 0
    failed = 0
    with SessionLocal() as db:
        model_name = _embedding_model_name()
        courses = db.scalars(select(Course).order_by(Course.id)).all()
        for course in courses:
            digest = content_hash(course)
            row = db.get(CourseEmbedding, course.id)
            if row is not None and row.content_hash == digest and row.model == model_name:
                continue
            try:
                vector = _embed_text(content(course))
                if row is None:
                    row = CourseEmbedding(course_id=course.id, model=model_name,
                                          content_hash=digest, embedding=vector)
                    db.add(row)
                else:
                    row.model = model_name
                    row.content_hash = digest
                    row.embedding = vector
                db.commit()
                updated += 1
            except (HTTPException, SQLAlchemyError, TypeError, ValueError):
                db.rollback()
                failed += 1
                logger.warning("embedding_failed course_id=%s", course.id)
    logger.info("reindex_finished updated=%s failed=%s", updated, failed)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
