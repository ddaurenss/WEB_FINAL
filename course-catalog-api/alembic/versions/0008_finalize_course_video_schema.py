"""Match the course, video and progress tables to the final project contract."""

import sqlalchemy as sa
from alembic import op

revision = "0008_final_schema"
down_revision = "0007_align_types"
branch_labels = None
depends_on = None


def upgrade():
    op.create_check_constraint(
        op.f("courses_id_format_check"),
        "courses",
        "char_length(id) <= 64 AND id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'",
    )
    op.create_check_constraint(op.f("courses_title_length_check"), "courses", "char_length(title) BETWEEN 3 AND 120")
    op.create_check_constraint(op.f("courses_description_length_check"), "courses", "char_length(description) <= 2000")
    op.create_check_constraint(op.f("courses_level_check"), "courses", "level IN ('beginner', 'intermediate', 'advanced')")
    op.drop_constraint(op.f("students_name_check"), "students", type_="check")
    op.create_check_constraint(op.f("students_name_check"), "students", "char_length(name) BETWEEN 2 AND 120")
    for column in ("level", "is_elective", "likes"):
        op.create_index(op.f(f"courses_{column}_idx"), "courses", [column])

    op.drop_index(op.f("ix_lessons_course_id"), table_name="lessons")
    op.alter_column("lessons", "duration_seconds", existing_type=sa.Integer(), server_default=None)
    op.execute("UPDATE lessons SET duration_seconds = 1 WHERE duration_seconds < 1")
    op.execute("UPDATE lessons SET duration_seconds = 21600 WHERE duration_seconds > 21600")
    op.execute("UPDATE lessons SET video_path = regexp_replace(video_path, '^.*/', '') WHERE video_path IS NOT NULL")
    op.execute("UPDATE lessons SET video_type = CASE video_type WHEN 'video/mp4' THEN 'mp4' WHEN 'video/webm' THEN 'webm' ELSE NULL END")
    op.execute("UPDATE lessons SET video_path = NULL, video_type = NULL, video_size = NULL WHERE video_type IS NULL")
    op.alter_column("lessons", "video_path", new_column_name="video_key", existing_type=sa.Text(), existing_nullable=True)
    op.create_unique_constraint(op.f("lessons_video_key_key"), "lessons", ["video_key"])
    op.create_check_constraint(op.f("lessons_title_length_check"), "lessons", "char_length(title) BETWEEN 3 AND 120")
    op.create_check_constraint(op.f("lessons_description_length_check"), "lessons", "char_length(description) <= 2000")
    op.create_check_constraint(op.f("lessons_duration_seconds_check"), "lessons", "duration_seconds BETWEEN 1 AND 21600")
    op.create_check_constraint(
        op.f("lessons_video_metadata_check"),
        "lessons",
        "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR "
        "(video_key IS NOT NULL AND video_type IN ('mp4', 'webm') AND video_size > 0)",
    )
    op.create_index(op.f("lessons_course_id_idx"), "lessons", ["course_id"])

    op.add_column("lesson_progress", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE lesson_progress SET completed_at = updated_at WHERE completed IS TRUE")
    op.drop_constraint(op.f("lesson_progress_lesson_id_student_id_key"), "lesson_progress", type_="unique")
    op.drop_constraint(op.f("lesson_progress_pkey"), "lesson_progress", type_="primary")
    op.drop_index(op.f("ix_lesson_progress_lesson_id"), table_name="lesson_progress")
    op.drop_index(op.f("ix_lesson_progress_student_id"), table_name="lesson_progress")
    op.drop_column("lesson_progress", "id")
    op.drop_column("lesson_progress", "completed")
    op.drop_column("lesson_progress", "updated_at")
    op.create_primary_key(op.f("lesson_progress_pkey"), "lesson_progress", ["student_id", "lesson_id"])
    op.create_index(op.f("lesson_progress_lesson_id_idx"), "lesson_progress", ["lesson_id"])

    op.drop_index(op.f("ix_favorites_student_id"), table_name="favorites")
    op.drop_index(op.f("ix_favorites_course_id"), table_name="favorites")
    op.create_index(op.f("favorites_course_id_idx"), "favorites", ["course_id"])


def downgrade():
    op.drop_index(op.f("favorites_course_id_idx"), table_name="favorites")
    op.create_index(op.f("ix_favorites_course_id"), "favorites", ["course_id"])
    op.create_index(op.f("ix_favorites_student_id"), "favorites", ["student_id"])

    op.drop_index(op.f("lesson_progress_lesson_id_idx"), table_name="lesson_progress")
    op.drop_constraint(op.f("lesson_progress_pkey"), "lesson_progress", type_="primary")
    op.add_column("lesson_progress", sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False))
    op.create_primary_key(op.f("lesson_progress_pkey"), "lesson_progress", ["id"])
    op.add_column("lesson_progress", sa.Column("completed", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.add_column("lesson_progress", sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.execute("UPDATE lesson_progress SET completed = completed_at IS NOT NULL, updated_at = COALESCE(completed_at, now())")
    op.drop_column("lesson_progress", "completed_at")
    op.create_unique_constraint(op.f("lesson_progress_lesson_id_student_id_key"), "lesson_progress", ["lesson_id", "student_id"])
    op.create_index(op.f("ix_lesson_progress_student_id"), "lesson_progress", ["student_id"])
    op.create_index(op.f("ix_lesson_progress_lesson_id"), "lesson_progress", ["lesson_id"])

    op.drop_index(op.f("lessons_course_id_idx"), table_name="lessons")
    for name in (
        op.f("lessons_video_metadata_check"),
        op.f("lessons_duration_seconds_check"),
        op.f("lessons_description_length_check"),
        op.f("lessons_title_length_check"),
    ):
        op.drop_constraint(name, "lessons", type_="check")
    op.drop_constraint(op.f("lessons_video_key_key"), "lessons", type_="unique")
    op.alter_column("lessons", "video_key", new_column_name="video_path", existing_type=sa.Text(), existing_nullable=True)
    op.create_index(op.f("ix_lessons_course_id"), "lessons", ["course_id"])

    for column in ("likes", "is_elective", "level"):
        op.drop_index(op.f(f"courses_{column}_idx"), table_name="courses")
    for name in (
        op.f("courses_level_check"),
        op.f("courses_description_length_check"),
        op.f("courses_title_length_check"),
        op.f("courses_id_format_check"),
    ):
        op.drop_constraint(name, "courses", type_="check")
    op.drop_constraint(op.f("students_name_check"), "students", type_="check")
    op.create_check_constraint(op.f("students_name_check"), "students", "char_length(name) >= 2")
