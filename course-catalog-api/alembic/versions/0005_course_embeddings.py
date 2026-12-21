"""Store deterministic course search vectors."""
from alembic import op
import sqlalchemy as sa
revision = "0005_embeddings"
down_revision = "0004_lessons"
branch_labels = None
depends_on = None
def upgrade():
    op.create_table("course_embeddings",
        sa.Column("course_id", sa.Text(), sa.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("model", sa.Text(), nullable=False), sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("embedding", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
def downgrade(): op.drop_table("course_embeddings")
