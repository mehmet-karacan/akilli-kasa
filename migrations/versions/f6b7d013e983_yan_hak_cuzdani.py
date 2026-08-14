"""yan_hak_cuzdani

Revision ID: f6b7d013e983
Revises: e4a5c901d872
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f6b7d013e983"
down_revision: str | None = "e4a5c901d872"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "yan_hak_cuzdani",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ad", sa.String(length=150), nullable=False),
        sa.Column("saglayici", sa.String(length=100), nullable=False),
        sa.Column("referans_sonu", sa.String(length=4), nullable=False),
        sa.Column("bakiye", sa.Numeric(18, 2), nullable=True),
        sa.Column("bakiye_tarihi", sa.DateTime(timezone=True), nullable=True),
        sa.Column("aktif", sa.Boolean(), nullable=False),
        sa.Column("olusturulma_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ad"),
    )
    op.create_table(
        "yan_hak_hareketi",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cuzdan_id", sa.Integer(), nullable=False),
        sa.Column("islem_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tur", sa.String(length=20), nullable=False),
        sa.Column("tutar", sa.Numeric(18, 2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("isyeri", sa.String(length=200), nullable=False),
        sa.Column("aciklama", sa.Text(), nullable=False),
        sa.Column("parmak_izi", sa.String(length=64), nullable=False),
        sa.Column("kaynak_sha256", sa.String(length=64), nullable=False),
        sa.Column("eslesen_islem_id", sa.Integer(), nullable=True),
        sa.Column("olusturulma_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["cuzdan_id"], ["yan_hak_cuzdani.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["eslesen_islem_id"], ["islem.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("parmak_izi"),
    )
    op.create_index(
        op.f("ix_yan_hak_hareketi_islem_zamani"),
        "yan_hak_hareketi",
        ["islem_zamani"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_yan_hak_hareketi_islem_zamani"), table_name="yan_hak_hareketi")
    op.drop_table("yan_hak_hareketi")
    op.drop_table("yan_hak_cuzdani")
