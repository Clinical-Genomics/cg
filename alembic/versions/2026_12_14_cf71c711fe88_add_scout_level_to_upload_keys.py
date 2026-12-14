"""add scout level to upload keys

Revision ID: cf71c711fe88
Revises: 769d6dcd1e39
Create Date: 2026-12-14 10:27:48.672258

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "cf71c711fe88"
down_revision = "769d6dcd1e39"
branch_labels = None
depends_on = None

scout_levels = ("case", "sample")
CONSTRAINT_NAME = "ck_upload_keys_scout_key_and_level_together"


def upgrade():
    op.add_column(
        "upload_keys", column=sa.Column("scout_level", sa.Enum(*scout_levels), nullable=True)
    )
    op.create_check_constraint(
        constraint_name=CONSTRAINT_NAME,
        table_name="upload_keys",
        condition=(
            "(scout_key IS NULL AND scout_level IS NULL) "
            "OR (scout_key IS NOT NULL AND scout_level IS NOT NULL)"
        ),
    )


def downgrade():
    op.drop_constraint(
        constraint_name=CONSTRAINT_NAME,
        table_name="upload_keys",
        type_="check",
    )
    op.drop_column("upload_keys", "scout_level")
