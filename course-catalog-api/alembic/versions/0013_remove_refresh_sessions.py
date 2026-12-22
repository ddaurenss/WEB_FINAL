"""Remove obsolete refresh sessions after switching to short-lived JWTs.

Existing refresh hashes cannot be recovered on downgrade.
"""
import sqlalchemy as sa
from alembic import op

revision = "0013_remove_refresh_sessions"
down_revision = "0012_media_chunks"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index("refresh_sessions_user_id_idx", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")


def downgrade():
    op.create_table(
        "refresh_sessions",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("refresh_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("refresh_sessions_user_id_idx", "refresh_sessions", ["user_id"])
