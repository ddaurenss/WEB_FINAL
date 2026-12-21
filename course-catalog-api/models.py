from datetime import datetime

from db import Base
from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("credits > 0", name="credits"),
        CheckConstraint("likes >= 0", name="likes"),
        CheckConstraint("char_length(id) <= 64 AND id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="id_format"),
        CheckConstraint("char_length(title) BETWEEN 3 AND 120", name="title_length"),
        CheckConstraint("char_length(description) <= 2000", name="description_length"),
        CheckConstraint("level IN ('beginner', 'intermediate', 'advanced')", name="level"),
        Index("courses_level_idx", "level"),
        Index("courses_is_elective_idx", "is_elective"),
        Index("courses_likes_idx", "likes"),
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    description: Mapped[str]
    credits: Mapped[int]
    is_elective: Mapped[bool] = mapped_column(server_default=text("false"))
    likes: Mapped[int] = mapped_column(server_default=text("0"))
    level: Mapped[str]
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="course", passive_deletes=True)
    tags: Mapped[list["Tag"]] = relationship(secondary="course_tags", back_populates="courses", order_by="Tag.name")


course_tags = Table(
    "course_tags",
    Base.metadata,
    Column("course_id", Text, ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", BigInteger, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND char_length(slug) <= 64", name="slug_format"),
        CheckConstraint("char_length(name) BETWEEN 2 AND 80", name="name_length"),
        UniqueConstraint("slug"),
    )
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    slug: Mapped[str]
    name: Mapped[str]
    courses: Mapped[list[Course]] = relationship(secondary=course_tags, back_populates="tags")

class Student(Base):
    __tablename__ = "students"
    __table_args__ = (CheckConstraint("char_length(name) BETWEEN 2 AND 120", name="name"),)
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="student", passive_deletes=True)

class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('student', 'admin')", name="role"),)
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(server_default=text("'student'"))
    student_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("students.id", ondelete="SET NULL"), unique=True)

class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("course_id", "student_id"), Index("enrollments_student_id_idx", "student_id"))
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="RESTRICT"))
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"))
    enrolled_at: Mapped[datetime] = mapped_column(server_default=func.now())
    course: Mapped[Course] = relationship(back_populates="enrollments")
    student: Mapped[Student] = relationship(back_populates="enrollments")

class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (
        UniqueConstraint("course_id", "position"),
        UniqueConstraint("video_key"),
        CheckConstraint("position > 0", name="position"),
        CheckConstraint("char_length(title) BETWEEN 3 AND 120", name="title_length"),
        CheckConstraint("char_length(description) <= 2000", name="description_length"),
        CheckConstraint("duration_seconds BETWEEN 1 AND 21600", name="duration_seconds"),
        CheckConstraint("(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR (video_key IS NOT NULL AND video_type IN ('mp4', 'webm') AND video_size > 0)", name="video_metadata"),
        CheckConstraint("video_status IN ('draft', 'processing', 'ready', 'failed')", name="video_status"),
        CheckConstraint("video_status <> 'ready' OR video_key IS NOT NULL", name="ready_has_video"),
        Index("lessons_course_id_idx", "course_id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    position: Mapped[int]
    title: Mapped[str]
    description: Mapped[str] = mapped_column(server_default=text("''"))
    duration_seconds: Mapped[int]
    is_preview: Mapped[bool] = mapped_column(server_default=text("false"))
    video_key: Mapped[str | None]
    video_type: Mapped[str | None]
    video_size: Mapped[int | None] = mapped_column(BigInteger)
    video_status: Mapped[str] = mapped_column(server_default=text("'draft'"))
    video_codec: Mapped[str | None]
    poster_key: Mapped[str | None]

class MediaChunk(Base):
    __tablename__ = "media_chunks"
    __table_args__ = (CheckConstraint("part >= 0", name="part_nonnegative"),)
    key: Mapped[str] = mapped_column(primary_key=True)
    part: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (
        Index("lesson_progress_lesson_id_idx", "lesson_id"),
        CheckConstraint("position_seconds BETWEEN 0 AND 21600", name="position_seconds"),
    )
    student_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    lesson_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True)
    completed_at: Mapped[datetime | None]
    position_seconds: Mapped[int] = mapped_column(server_default=text("0"))


class CourseLike(Base):
    __tablename__ = "course_likes"
    __table_args__ = (Index("course_likes_user_id_idx", "user_id"),)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("course_id", "student_id", name="reviews_course_student_key"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating"),
        CheckConstraint("char_length(body) BETWEEN 10 AND 1000", name="body_length"),
        Index("reviews_course_visible_idx", "course_id", "is_hidden"),
    )
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    student_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("students.id", ondelete="CASCADE"))
    rating: Mapped[int]
    body: Mapped[str]
    is_hidden: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"
    __table_args__ = (Index("refresh_sessions_user_id_idx", "user_id"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    refresh_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

class CourseEmbedding(Base):
    __tablename__ = "course_embeddings"
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    model: Mapped[str]
    content_hash: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

class Certificate(Base):
    __tablename__ = "certificates"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="certificates_student_course_key"),
        CheckConstraint("code ~ '^WEB-[A-F0-9]{32}$' OR code ~ '^[A-Za-z0-9_-]{22}$'", name="code_format"),
        CheckConstraint("completed_lessons > 0 AND completed_lessons = total_lessons", name="completion"),
    )
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    student_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("students.id", ondelete="CASCADE"))
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    student_name: Mapped[str]
    course_title: Mapped[str]
    completed_lessons: Mapped[int]
    total_lessons: Mapped[int]
    issued_at: Mapped[datetime] = mapped_column(server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LessonTranscriptChunk(Base):
    __tablename__ = "lesson_transcript_chunks"
    __table_args__ = (
        UniqueConstraint("lesson_id", "chunk_index", name="lesson_transcript_chunks_lesson_chunk_key"),
        CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="timestamps"),
        Index("lesson_transcript_chunks_lesson_id_idx", "lesson_id"),
    )
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    lesson_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("lessons.id", ondelete="CASCADE"))
    chunk_index: Mapped[int]
    start_seconds: Mapped[int]
    end_seconds: Mapped[int]
    content: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(JSON)

class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (UniqueConstraint("student_id", "course_id"), Index("favorites_course_id_idx", "course_id"))
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    student_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("students.id", ondelete="CASCADE"))
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
