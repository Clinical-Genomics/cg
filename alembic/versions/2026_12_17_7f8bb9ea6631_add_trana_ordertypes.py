"""add trana ordertypes

Revision ID: 7f8bb9ea6631
Revises: cf71c711fe88
Create Date: 2026-12-17 11:52:44.544911

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "7f8bb9ea6631"
down_revision = "cf71c711fe88"
branch_labels = None
depends_on = None


old_order_types = [
    "BALSAMIC",
    "BALSAMIC_UMI",
    "FASTQ",
    "FLUFFY",
    "METAGENOME",
    "MICROBIAL_FASTQ",
    "MICROSALT",
    "MIP_DNA",
    "MIP_RNA",
    "NALLO",
    "PACBIO_LONG_READ",
    "RAREDISEASE",
    "RML",
    "RNAFUSION",
    "SARS_COV_2",
    "TAXPROFILER",
    "TOMTE",
]

new_order_types = sorted(old_order_types + ["TRANA_16S", "TRANA_ITS"])


def upgrade():
    op.alter_column(
        table_name="order_type_application",
        column_name="order_type",
        existing_type=sa.Enum(*old_order_types),
        type_=sa.Enum(*new_order_types),
        nullable=False,
    )


def downgrade():
    op.alter_column(
        table_name="order_type_application",
        column_name="order_type",
        existing_type=sa.Enum(*new_order_types),
        type_=sa.Enum(*old_order_types),
        nullable=False,
    )
