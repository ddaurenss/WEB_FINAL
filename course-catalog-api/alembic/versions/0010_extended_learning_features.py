"""Add course discovery, learning tools, sessions and media processing metadata."""

from alembic import op
import sqlalchemy as sa

revision = "0010_extended_features"
down_revision = "0009_certificates"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("lessons", sa.Column("video_status", sa.Text(), server_default=sa.text("'draft'"), nullable=False))
    op.add_column("lessons", sa.Column("video_codec", sa.Text(), nullable=True))
    op.add_column("lessons", sa.Column("poster_key", sa.Text(), nullable=True))
    op.execute("UPDATE lessons SET video_status = 'processing' WHERE video_key IS NOT NULL")
    op.create_check_constraint("lessons_video_status_check", "lessons", "video_status IN ('draft', 'processing', 'ready', 'failed')")
    op.create_check_constraint("lessons_ready_has_video_check", "lessons", "video_status <> 'ready' OR video_key IS NOT NULL")
    op.add_column("lesson_progress", sa.Column("position_seconds", sa.Integer(), server_default=sa.text("0"), nullable=False))
    op.create_check_constraint("lesson_progress_position_seconds_check", "lesson_progress", "position_seconds BETWEEN 0 AND 21600")
    op.add_column("certificates", sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "tags",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND char_length(slug) <= 64", name="tags_slug_format_check"),
        sa.CheckConstraint("char_length(name) BETWEEN 2 AND 80", name="tags_name_length_check"),
        sa.PrimaryKeyConstraint("id", name="tags_pkey"),
        sa.UniqueConstraint("slug", name="tags_slug_key"),
    )
    op.create_table(
        "course_tags",
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("tag_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE", name="course_tags_course_id_fkey"),
        sa.ForeignKeyConstraint(["tag_id"], ["tags.id"], ondelete="CASCADE", name="course_tags_tag_id_fkey"),
        sa.PrimaryKeyConstraint("course_id", "tag_id", name="course_tags_pkey"),
    )
    op.create_table(
        "course_likes",
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE", name="course_likes_course_id_fkey"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE", name="course_likes_user_id_fkey"),
        sa.PrimaryKeyConstraint("course_id", "user_id", name="course_likes_pkey"),
    )
    op.create_index("course_likes_user_id_idx", "course_likes", ["user_id"])

    op.create_table(
        "reviews",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_hidden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="reviews_rating_check"),
        sa.CheckConstraint("char_length(body) BETWEEN 10 AND 1000", name="reviews_body_length_check"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE", name="reviews_course_id_fkey"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE", name="reviews_student_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="reviews_pkey"),
        sa.UniqueConstraint("course_id", "student_id", name="reviews_course_student_key"),
    )
    op.create_index("reviews_course_visible_idx", "reviews", ["course_id", "is_hidden"])

    op.create_table(
        "refresh_sessions",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("refresh_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE", name="refresh_sessions_user_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="refresh_sessions_pkey"),
        sa.UniqueConstraint("refresh_hash", name="refresh_sessions_refresh_hash_key"),
    )
    op.create_index("refresh_sessions_user_id_idx", "refresh_sessions", ["user_id"])

    op.create_table(
        "lesson_transcript_chunks",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("lesson_id", sa.BigInteger(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("start_seconds", sa.Integer(), nullable=False),
        sa.Column("end_seconds", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", sa.JSON(), nullable=False),
        sa.CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="lesson_transcript_chunks_timestamps_check"),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE", name="lesson_transcript_chunks_lesson_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="lesson_transcript_chunks_pkey"),
        sa.UniqueConstraint("lesson_id", "chunk_index", name="lesson_transcript_chunks_lesson_chunk_key"),
    )
    op.create_index("lesson_transcript_chunks_lesson_id_idx", "lesson_transcript_chunks", ["lesson_id"])


def downgrade():
    op.drop_index("lesson_transcript_chunks_lesson_id_idx", table_name="lesson_transcript_chunks")
    op.drop_table("lesson_transcript_chunks")
    op.drop_index("refresh_sessions_user_id_idx", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")
    op.drop_index("reviews_course_visible_idx", table_name="reviews")
    op.drop_table("reviews")
    op.drop_index("course_likes_user_id_idx", table_name="course_likes")
    op.drop_table("course_likes")
    op.drop_table("course_tags")
    op.drop_table("tags")
    op.drop_column("certificates", "revoked_at")
    op.drop_constraint("lesson_progress_position_seconds_check", "lesson_progress", type_="check")
    op.drop_column("lesson_progress", "position_seconds")
    op.drop_constraint("lessons_ready_has_video_check", "lessons", type_="check")
    op.drop_constraint("lessons_video_status_check", "lessons", type_="check")
    op.drop_column("lessons", "poster_key")
    op.drop_column("lessons", "video_codec")
    op.drop_column("lessons", "video_status")
