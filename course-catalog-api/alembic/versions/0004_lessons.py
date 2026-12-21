"""Add lessons, video metadata and student progress."""
from alembic import op
import sqlalchemy as sa

revision = "0004_lessons"
down_revision = "0003"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("lessons",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("course_id", sa.String(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False), sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String(), server_default="", nullable=False),
        sa.Column("duration_seconds", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_preview", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("video_path", sa.String()), sa.Column("video_type", sa.String()), sa.Column("video_size", sa.BigInteger()),
        sa.UniqueConstraint("course_id", "position"), sa.CheckConstraint("position > 0", name="position"))
    op.create_index("ix_lessons_course_id", "lessons", ["course_id"])
    op.create_table("lesson_progress",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("lesson_id", sa.BigInteger(), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("student_id", sa.BigInteger(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("completed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("lesson_id", "student_id"))
    op.create_index("ix_lesson_progress_lesson_id", "lesson_progress", ["lesson_id"])
    op.create_index("ix_lesson_progress_student_id", "lesson_progress", ["student_id"])

def downgrade():
    op.drop_table("lesson_progress")
    op.drop_table("lessons")
