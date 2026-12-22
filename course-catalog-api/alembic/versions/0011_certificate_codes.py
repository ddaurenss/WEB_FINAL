"""Accept URL-safe certificate codes while preserving existing links."""
from alembic import op

revision = "0011_certificate_codes"
down_revision = "0010_extended_features"
branch_labels = None
depends_on = None

def upgrade():
    op.drop_constraint(op.f("certificates_certificates_code_format_check_check"), "certificates", type_="check")
    op.create_check_constraint(op.f("certificates_code_format_check"), "certificates",
                               "code ~ '^WEB-[A-F0-9]{32}$' OR code ~ '^[A-Za-z0-9_-]{22}$'")

def downgrade():
    # Existing new-format certificates must be retained before downgrading.
    op.drop_constraint(op.f("certificates_code_format_check"), "certificates", type_="check")
    op.create_check_constraint(op.f("certificates_certificates_code_format_check_check"), "certificates", "code ~ '^WEB-[A-F0-9]{32}$'")
