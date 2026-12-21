"""Add student course favorites."""
from alembic import op
import sqlalchemy as sa
revision = "0006_favorites"
down_revision = "0005_embeddings"
branch_labels = None
depends_on = None
def upgrade():
    op.create_table("favorites",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("student_id", sa.BigInteger(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("course_id", sa.Text(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("student_id", "course_id"))
    op.create_index("ix_favorites_student_id", "favorites", ["student_id"])
    op.create_index("ix_favorites_course_id", "favorites", ["course_id"])
def downgrade(): op.drop_table("favorites")
