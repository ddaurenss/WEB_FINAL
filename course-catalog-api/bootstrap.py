"""Seed an idempotent local demo catalog; production gets only its admin account."""

import os
import shutil
import uuid
from pathlib import Path

from config import settings
from db import SessionLocal
from embeddings import MODEL, content, content_hash, embed
from models import (
    Course,
    CourseEmbedding,
    Enrollment,
    Lesson,
    LessonProgress,
    Review,
    Student,
    Tag,
    User,
)
from security import password_hash
from sqlalchemy import func, select

COURSES = [
    ("modern-frontend", "Modern Frontend: React & Next.js", "React, Server Components, App Router and accessible interfaces.", 5, False, 24, "intermediate"),
    ("backend-fastapi", "Backend Foundations: FastAPI", "Build secure APIs with FastAPI, Pydantic and SQLAlchemy.", 5, False, 19, "intermediate"),
    ("databases-postgresql", "Relational Databases: PostgreSQL", "Schemas, transactions, SQL constraints and Alembic migrations.", 5, False, 15, "intermediate"),
    ("api-design", "API Design: REST vs GraphQL", "Compare REST and GraphQL with an end-to-end catalog project.", 4, True, 11, "beginner"),
    ("web-security", "Web Security Essentials", "JWT, XSS, CSRF, SQL injection and safe file uploads.", 4, False, 21, "intermediate"),
    ("ai-integration", "AI/LLM Integration", "Practical AI integration patterns, embeddings and grounded answers.", 5, True, 32, "beginner"),
    ("typescript-patterns", "TypeScript for Reliable Web Apps", "Strict types, validation and safe async application code.", 4, True, 8, "beginner"),
    ("devops-docker", "Docker and Delivery Pipelines", "Compose, health checks, persistent volumes and continuous integration.", 5, False, 13, "intermediate"),
    ("graphql-apis", "GraphQL APIs with Strawberry", "Schema design, access control, batching and query limits.", 4, True, 7, "advanced"),
    ("python-testing", "Python API Testing", "Repeatable HTTP tests, fixtures, negative cases and coverage.", 4, False, 10, "beginner"),
    ("accessible-ui", "Accessible Interface Design", "Keyboard navigation, visible focus and responsive layouts.", 3, True, 6, "beginner"),
    ("semantic-search", "Semantic Search and RAG", "Embeddings, similarity ranking and answers grounded in a catalog.", 5, False, 17, "advanced"),
]

LESSONS = {
    "modern-frontend": [
        ("React component model", "Separate display, state and data access into focused components."),
        ("Server and Client Components", "Keep data loading on the server and add browser code only where needed."),
        ("Accessible App Router pages", "Build navigable pages with loading, error and empty states."),
    ],
    "backend-fastapi": [
        ("Pydantic request validation", "Validate incoming data at the HTTP boundary with explicit limits."),
        ("FastAPI dependency injection", "Share database sessions and authentication checks between routes."),
        ("Transactional service layer", "Commit application changes once and translate domain errors consistently."),
    ],
    "databases-postgresql": [
        ("Keys and constraints", "Use primary keys, foreign keys, unique constraints and check constraints."),
        ("Indexes and query plans", "Index filter and join columns and confirm the plan with EXPLAIN."),
        ("Alembic migrations", "Move a schema forward and verify models against an empty database."),
    ],
    "api-design": [
        ("Resource-oriented REST", "Model course operations as clear resources and HTTP methods."),
        ("GraphQL schema basics", "Define fields and inputs that match how clients read the catalog."),
        ("Choosing a boundary", "Use REST for streaming uploads and GraphQL for nested course views."),
    ],
    "web-security": [
        ("JWT and server sessions", "Keep the bearer token in an httpOnly cookie and verify roles in the API."),
        ("CSRF and origin checks", "Require same-origin requests for cookie-authenticated mutations."),
        ("Safe video upload", "Check the file signature and stream bytes into a private volume."),
    ],
    "ai-integration": [
        ("Embeddings", "Represent public course content as vectors for semantic matching."),
        ("Catalog search", "Rank courses by cosine similarity and apply a documented score threshold."),
        ("Grounded answers", "Pass only retrieved public courses and return their source links."),
    ],
    "typescript-patterns": [
        ("Strict TypeScript", "Represent API responses and UI states with explicit types."),
        ("Safe form parsing", "Convert form strings at the boundary and validate before sending."),
        ("Predictable async state", "Show loading, success and recoverable failure states."),
    ],
    "devops-docker": [
        ("Compose service health", "Wait for PostgreSQL and API health before starting the frontend."),
        ("Persistent video storage", "Keep uploads in a named volume outside the container layer."),
        ("Continuous integration", "Build images, audit dependencies and run repeatable smoke checks."),
    ],
    "graphql-apis": [
        ("Schema and resolvers", "Map GraphQL fields to typed application operations."),
        ("Authorization in GraphQL", "Check ownership and role on every protected resolver."),
        ("DataLoader batching", "Batch nested reads to prevent one database query per course."),
    ],
    "python-testing": [
        ("HTTP smoke checks", "Exercise the running API with isolated, uniquely named records."),
        ("Negative scenarios", "Verify expected 401, 403, 404, 409 and validation errors."),
        ("Repeatable cleanup", "Remove temporary test data even when an assertion fails."),
    ],
    "accessible-ui": [
        ("Keyboard-first interaction", "Keep every action reachable with a visible focus indicator."),
        ("Labels and announcements", "Connect controls to labels and announce state changes."),
        ("Responsive layouts", "Test narrow and wide viewports without horizontal scrolling."),
    ],
    "semantic-search": [
        ("Preparing searchable text", "Build embedding input from a course title, description and level."),
        ("Ranking candidates", "Compare query and catalog vectors without calling a chat model."),
        ("Retrieval-augmented answers", "Answer from retrieved course records and cite the sources."),
    ],
}

TAG_DATA = {
    "frontend": "Frontend",
    "backend": "Backend",
    "api": "API design",
    "database": "Databases",
    "security": "Security",
    "ai": "AI and search",
    "devops": "DevOps",
    "testing": "Testing",
    "accessibility": "Accessibility",
    "graphql": "GraphQL",
    "typescript": "TypeScript",
}

COURSE_TAGS = {
    "modern-frontend": ["frontend", "typescript", "accessibility"],
    "backend-fastapi": ["backend", "api", "testing"],
    "databases-postgresql": ["database", "backend"],
    "api-design": ["api", "graphql", "backend"],
    "web-security": ["security", "backend"],
    "ai-integration": ["ai", "backend"],
    "typescript-patterns": ["typescript", "frontend", "testing"],
    "devops-docker": ["devops", "testing"],
    "graphql-apis": ["graphql", "api", "backend"],
    "python-testing": ["testing", "backend"],
    "accessible-ui": ["accessibility", "frontend"],
    "semantic-search": ["ai", "backend"],
}

DEMO_STUDENTS = [
    ("aigerim@example.com", "Aigerim Sadykova", "aigerim-demo-pass"),
    ("daniyar@example.com", "Daniyar Akhmetov", "daniyar-demo-pass"),
    ("asel@example.com", "Asel Nur", "asel-demo-password"),
    ("student04@example.com", "Demo Student Four", "student-demo-pass-04"),
    ("student05@example.com", "Demo Student Five", "student-demo-pass-05"),
    ("student06@example.com", "Demo Student Six", "student-demo-pass-06"),
    ("student07@example.com", "Demo Student Seven", "student-demo-pass-07"),
    ("student08@example.com", "Demo Student Eight", "student-demo-pass-08"),
]

VIDEO_DIR = Path(os.getenv("VIDEO_DIR", "/data/videos"))
SAMPLE_VIDEO = Path(__file__).parent / "seed" / "sample.mp4"


def ensure_demo_video(db, lesson: Lesson) -> None:
    if lesson.video_key:
        current = VIDEO_DIR / lesson.video_key
        if current.is_file():
            return
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    key = (f"seed-{lesson.course_id}-{lesson.position}.mp4" if settings.env == "production"
           else f"{uuid.uuid4().hex}.mp4")
    destination = VIDEO_DIR / key
    shutil.copyfile(SAMPLE_VIDEO, destination)
    lesson.video_key = key
    lesson.video_type = "mp4"
    lesson.video_size = destination.stat().st_size
    lesson.video_status = "processing"
    lesson.video_codec = None
    lesson.poster_key = None


with SessionLocal() as db:
    seed_catalog = settings.env != "production" or (
        os.getenv("SEED_CATALOG", "false").casefold() == "true"
        and db.scalar(select(func.count(Course.id))) == 0
    )
    if seed_catalog:
        for course_id, title, description, credits, elective, likes, level in COURSES:
            course = db.get(Course, course_id)
            if course is None:
                course = Course(id=course_id, title=title, description=description, credits=credits,
                                is_elective=elective, likes=likes, level=level)
                db.add(course)

        students: dict[str, Student] = {}
        if settings.env != "production":
            admin_email = "admin@example.com"
            admin = db.scalar(select(User).where(User.email == admin_email))
            if admin is None:
                db.add(User(email=admin_email, password_hash=password_hash.hash("admin-demo-password"), role="admin"))
            for email, name, password in DEMO_STUDENTS:
                normalized = email.casefold()
                student = db.scalar(select(Student).where(Student.email == normalized))
                if student is None:
                    student = Student(name=name, email=normalized)
                    db.add(student)
                    db.flush()
                students[normalized] = student
                user = db.scalar(select(User).where(User.email == normalized))
                if user is None:
                    db.add(User(email=normalized, password_hash=password_hash.hash(password), role="student", student_id=student.id))

        db.flush()
        tag_rows: dict[str, Tag] = {}
        for slug, name in TAG_DATA.items():
            tag = db.scalar(select(Tag).where(Tag.slug == slug))
            if tag is None:
                tag = Tag(slug=slug, name=name)
                db.add(tag)
                db.flush()
            tag_rows[slug] = tag
        for course_id, slugs in COURSE_TAGS.items():
            course = db.get(Course, course_id)
            if course is not None and not course.tags:
                course.tags = [tag_rows[slug] for slug in slugs]

        for course_id, topics in LESSONS.items():
            for position, (title, description) in enumerate(topics, start=1):
                lesson = db.scalar(select(Lesson).where(Lesson.course_id == course_id, Lesson.position == position))
                if lesson is None:
                    lesson = Lesson(course_id=course_id, position=position, title=title, description=description,
                                    duration_seconds=5, is_preview=(position == 1))
                    db.add(lesson)
                    db.flush()
                if lesson.title == title and not lesson.video_key:
                    ensure_demo_video(db, lesson)

        db.flush()
        if settings.env != "production":
            for email, course_id in (("aigerim@example.com", "modern-frontend"), ("daniyar@example.com", "backend-fastapi")):
                student = students[email]
                enrollment = db.scalar(select(Enrollment).where(Enrollment.student_id == student.id, Enrollment.course_id == course_id))
                if enrollment is None:
                    db.add(Enrollment(student_id=student.id, course_id=course_id))
            db.flush()
            for email, course_id, rating, body in (
                ("aigerim@example.com", "modern-frontend", 5, "Clear explanations and a useful project walkthrough."),
                ("daniyar@example.com", "backend-fastapi", 4, "Good API examples and practical validation tips."),
            ):
                student = students[email]
                review = db.scalar(select(Review).where(Review.student_id == student.id, Review.course_id == course_id))
                if review is None:
                    db.add(Review(student_id=student.id, course_id=course_id, rating=rating, body=body))
            db.flush()
            aigerim = students["aigerim@example.com"]
            first_lesson = db.scalar(select(Lesson).where(Lesson.course_id == "modern-frontend", Lesson.position == 1))
            if first_lesson is not None:
                progress = db.get(LessonProgress, (aigerim.id, first_lesson.id))
                if progress is None:
                    db.add(LessonProgress(student_id=aigerim.id, lesson_id=first_lesson.id, completed_at=func.now()))

        db.commit()

    # Build the local index without contacting an external provider.
    # Live indexes are populated explicitly with reindex.py.
    if settings.ai_mode == "mock":
        model = f"{MODEL}-{settings.embedding_dimensions}"
        for course in db.scalars(select(Course)):
            digest = content_hash(course)
            row = db.get(CourseEmbedding, course.id)
            if row is None:
                db.add(CourseEmbedding(course_id=course.id, model=model, content_hash=digest,
                                       embedding=embed(content(course), settings.embedding_dimensions)))
            elif row.model != model or row.content_hash != digest:
                row.model, row.content_hash = model, digest
                row.embedding = embed(content(course), settings.embedding_dimensions)
        db.commit()

    if settings.env == "production" and os.getenv("SEED_CATALOG", "false").casefold() == "true":
        # Restore bundled sample media after an ephemeral host restarts. Uploaded
        # videos have random keys and are never replaced by sample media.
        for lesson in db.scalars(select(Lesson).where(Lesson.video_key.like("seed-%"))):
            source = VIDEO_DIR / lesson.video_key
            poster = VIDEO_DIR / lesson.poster_key if lesson.poster_key else None
            if not source.is_file():
                source.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SAMPLE_VIDEO, source)
                lesson.video_status = "processing"
                lesson.poster_key = None
            elif poster is None or not poster.is_file():
                lesson.video_status = "processing"
                lesson.poster_key = None
        db.commit()

    if settings.env == "production" and db.scalar(select(User.id).where(User.role == "admin")) is None:
        if not settings.admin_email or not settings.admin_password:
            raise RuntimeError("ADMIN_EMAIL and ADMIN_PASSWORD are required to create the first production administrator")
        if not 15 <= len(settings.admin_password) <= 128:
            raise RuntimeError("ADMIN_PASSWORD must be between 15 and 128 characters")
        db.add(User(email=settings.admin_email.casefold(), password_hash=password_hash.hash(settings.admin_password), role="admin"))
        db.commit()
