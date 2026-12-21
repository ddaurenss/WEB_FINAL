"""Refresh deterministic mock or configured live course vectors."""
from sqlalchemy import select
from db import SessionLocal
from models import Course, CourseEmbedding
from embeddings import MODEL as MOCK_MODEL, content as course_content, content_hash
from config import settings
from main import _embed_text
model = settings.openai_embedding_model if settings.ai_mode == "live" else MOCK_MODEL
with SessionLocal() as db:
    for course in db.scalars(select(Course)).all():
        digest = content_hash(course)
        row = db.get(CourseEmbedding, course.id)
        if row is None or row.content_hash != digest or row.model != model:
            vector = _embed_text(course_content(course))
            if row is None:
                db.add(CourseEmbedding(course_id=course.id, model=model, content_hash=digest, embedding=vector))
            else:
                row.model, row.content_hash, row.embedding = model, digest, vector
    db.commit()
print("Course embeddings are current")
