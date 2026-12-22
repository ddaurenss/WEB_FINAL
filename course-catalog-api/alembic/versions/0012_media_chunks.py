"""Store uploaded media in PostgreSQL on ephemeral hosts."""
import sqlalchemy as sa
from alembic import op

revision = "0012_media_chunks"
down_revision = "0011_certificate_codes"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "media_chunks",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("part", sa.Integer(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.PrimaryKeyConstraint("key", "part", name="media_chunks_pkey"),
        sa.CheckConstraint("part >= 0", name="media_chunks_part_nonnegative_check"),
    )


def downgrade():
    op.drop_table("media_chunks")
