"""split trana

Revision ID: 769d6dcd1e39
Revises: e49717ca08d4
Create Date: 2026-12-01 11:37:33.313441

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "769d6dcd1e39"
down_revision = "e49717ca08d4"
branch_labels = None
depends_on = None


outdated_workflow_list = (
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
    "trana",
)

current_workflow_list = (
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
    "trana-16s",
    "trana-its",
)

outdated_enum = sa.Enum(*outdated_workflow_list)
current_enum = sa.Enum(*current_workflow_list)


def upgrade():
    op.alter_column("application_limitations", "workflow", type_=current_enum)
    op.alter_column("analysis", "workflow", type_=current_enum)
    op.alter_column("case", "data_analysis", type_=current_enum)


def downgrade():
    op.alter_column("application_limitations", "workflow", type_=outdated_enum)
    op.alter_column("analysis", "workflow", type_=outdated_enum)
    op.alter_column("case", "data_analysis", type_=outdated_enum)
