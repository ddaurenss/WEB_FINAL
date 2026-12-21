"""Create local demo catalog and accounts once on first container start."""
from sqlalchemy import select
from db import SessionLocal
from models import Course, Student, User
from security import password_hash
from config import settings

COURSES = [
    ("modern-frontend", "Modern Frontend: React & Next.js", "React, Server Components, and the App Router.", 5, False, 24, "intermediate"),
    ("backend-fastapi", "Backend Foundations: FastAPI", "Build secure APIs with FastAPI and SQLAlchemy.", 5, False, 19, "intermediate"),
    ("databases-postgresql", "Relational Databases: PostgreSQL", "Schemas, SQL, and migrations with Alembic.", 5, False, 15, "intermediate"),
    ("api-design", "API Design: REST vs GraphQL", "Compare REST and GraphQL in one hands-on project.", 4, True, 11, "beginner"),
    ("web-security", "Web Security Essentials", "JWT, XSS, CSRF, and SQL injection defense.", 4, False, 21, "intermediate"),
    ("ai-integration", "AI/LLM Integration", "Practical AI integration patterns.", 5, True, 32, "beginner"),
]
with SessionLocal() as db:
    if db.scalar(select(Course.id).limit(1)) is None:
        for id_, title, description, credits, elective, likes, level in COURSES:
            db.add(Course(id=id_, title=title, description=description, credits=credits, is_elective=elective, likes=likes, level=level))
        db.flush()
    if settings.env == "production":
        if not db.scalar(select(User.id).limit(1)):
            if not settings.admin_email or not settings.admin_password:
                raise RuntimeError("ADMIN_EMAIL and ADMIN_PASSWORD are required to create the first production administrator")
            db.add(User(email=settings.admin_email.casefold(), password_hash=password_hash.hash(settings.admin_password), role="admin"))
    elif db.scalar(select(User.id).limit(1)) is None:
        demo = [("admin@example.com", "Admin", "admin-demo-password", "admin"),
                ("aigerim@example.com", "Aigerim Sadykova", "aigerim-demo-pass", "student"),
                ("daniyar@example.com", "Daniyar Akhmetov", "daniyar-demo-pass", "student"),
                ("asel@example.com", "Asel Nur", "asel-demo-password", "student")]
        for email, name, password, role in demo:
            student_id = None
            if role == "student":
                student = db.scalar(select(Student).where(Student.email == email))
                if student is None:
                    student = Student(name=name, email=email); db.add(student); db.flush()
                student_id = student.id
            db.add(User(email=email, password_hash=password_hash.hash(password), role=role, student_id=student_id))
    db.commit()
