"""Issue verifiable certificates for completed courses."""

import sqlalchemy as sa
from alembic import op

revision = "0009_certificates"
down_revision = "0008_final_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "certificates",
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("student_name", sa.Text(), nullable=False),
        sa.Column("course_title", sa.Text(), nullable=False),
        sa.Column("completed_lessons", sa.Integer(), nullable=False),
        sa.Column("total_lessons", sa.Integer(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("code ~ '^WEB-[A-F0-9]{32}$'", name="certificates_code_format_check"),
        sa.CheckConstraint("completed_lessons > 0 AND completed_lessons = total_lessons", name="certificates_completion_check"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("code"),
        sa.UniqueConstraint("student_id", "course_id", name="certificates_student_course_key"),
    )


def downgrade():
    op.drop_table("certificates")
