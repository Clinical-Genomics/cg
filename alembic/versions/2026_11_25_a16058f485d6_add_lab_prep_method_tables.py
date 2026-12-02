"""add lab prep method tables

Revision ID: a16058f485d6
Revises: 203421044513
Create Date: 2026-11-25 00:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "a16058f485d6"
down_revision = "203421044513"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "lab_prep_method",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(32), nullable=False, unique=True),
    )
    op.create_table(
        "lab_prep_method_version",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("major", sa.Integer, nullable=False),
        sa.Column("minor", sa.Integer, nullable=False),
        sa.Column("validation_link", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=True),
        sa.Column(
            "lab_prep_method_id", sa.Integer, sa.ForeignKey("lab_prep_method.id"), nullable=False
        ),
        sa.Column("created_by_id", sa.Integer, sa.ForeignKey("user.id"), nullable=True),
        sa.UniqueConstraint(
            "lab_prep_method_id", "major", "minor", name="_lab_prep_method_version_uc"
        ),
    )
    op.create_table(
        "sample_lab_prep_method_version",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "sample_id",
            sa.Integer,
            sa.ForeignKey("sample.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lab_prep_method_version_id",
            sa.Integer,
            sa.ForeignKey("lab_prep_method_version.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime, nullable=True),
        sa.UniqueConstraint(
            "sample_id", "lab_prep_method_version_id", name="_sample_lab_prep_method_version_uc"
        ),
    )


def downgrade():
    op.drop_table("sample_lab_prep_method_version")
    op.drop_table("lab_prep_method_version")
    op.drop_table("lab_prep_method")
