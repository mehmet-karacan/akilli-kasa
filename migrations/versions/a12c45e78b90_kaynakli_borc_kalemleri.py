"""kaynakli_borc_kalemleri

Revision ID: a12c45e78b90
Revises: f6b7d013e983
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a12c45e78b90"
down_revision: str | None = "f6b7d013e983"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "borc_kalemi",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kaynak_dosya_id", sa.Integer(), nullable=False),
        sa.Column("banka", sa.String(length=100), nullable=False),
        sa.Column("tur", sa.String(length=30), nullable=False),
        sa.Column("tutar", sa.Numeric(18, 2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("durum_tarihi", sa.DateTime(timezone=True), nullable=False),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("aktif", sa.Boolean(), nullable=False),
        sa.Column("olusturulma_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["kaynak_dosya_id"], ["kaynak_dosya.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kaynak_dosya_id", "banka", "tur"),
    )
    op.create_index(
        op.f("ix_borc_kalemi_durum_tarihi"), "borc_kalemi", ["durum_tarihi"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_borc_kalemi_durum_tarihi"), table_name="borc_kalemi")
    op.drop_table("borc_kalemi")
