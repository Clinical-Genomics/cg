"""add upload_keys

Revision ID: e49717ca08d4
Revises: 203421044513
Create Date: 2026-11-30 14:06:27.904120

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "e49717ca08d4"
down_revision = "11c84d89f2c1"
branch_labels = None
depends_on = None


workflows = (
    "balsamic",
    "balsamic-pon",
    "balsamic-umi",
    "demultiplex",
    "fluffy",
    "jasen",
    "microsalt",
    "mip-dna",
    "mip-rna",
    "mutant",
    "nallo",
    "oncoflow",
    "raredisease",
    "raw-data",
    "rnafusion",
    "rsync",
    "spring",
    "taxprofiler",
    "tomte",
    "trana_16s",
    "trana_its",
)


def upgrade():
    op.create_table(
        "upload_keys",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("file_type", sa.String(128), nullable=False, unique=False),
        sa.Column("workflow", sa.Enum(*workflows), nullable=False),
        sa.Column(
            "is_archived", sa.Boolean, nullable=False, server_default=sa.sql.expression.false()
        ),
        sa.Column("scout_key", sa.String(128), nullable=True),
        sa.Column("loqusdb_key", sa.String(128), nullable=True),
        sa.Column("chanjo_key", sa.String(128), nullable=True),
        sa.Column("upload_to_customer_inbox", sa.Boolean, nullable=False),
        sa.UniqueConstraint("file_type", "workflow", name="uq_upload_keys_file_type_workflow"),
    )


def downgrade():
    op.drop_table("upload_keys")
