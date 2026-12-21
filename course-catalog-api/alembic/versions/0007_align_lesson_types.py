"""Align lesson column types with SQLAlchemy metadata."""
from alembic import op
import sqlalchemy as sa
revision = "0007_align_types"
down_revision = "0006_favorites"
branch_labels = None
depends_on = None
def upgrade():
    for name in ("course_id", "title", "description", "video_path", "video_type"):
        op.alter_column("lessons", name, existing_type=sa.String(), type_=sa.Text(), existing_nullable=name in {"video_path", "video_type"})
    op.alter_column("lesson_progress", "updated_at", existing_type=sa.DateTime(timezone=False), type_=sa.DateTime(timezone=True), postgresql_using="updated_at AT TIME ZONE 'UTC'", existing_nullable=False)
def downgrade():
    op.alter_column("lesson_progress", "updated_at", existing_type=sa.DateTime(timezone=True), type_=sa.DateTime(timezone=False), postgresql_using="updated_at AT TIME ZONE 'UTC'", existing_nullable=False)
    for name in ("course_id", "title", "description", "video_path", "video_type"):
        op.alter_column("lessons", name, existing_type=sa.Text(), type_=sa.String(), existing_nullable=name in {"video_path", "video_type"})
