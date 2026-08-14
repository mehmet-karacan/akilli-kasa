"""bordro_ve_ucret_bildirimi

Revision ID: d8e41a906b35
Revises: c3a1bd7e40f2
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d8e41a906b35"
down_revision: str | None = "c3a1bd7e40f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bordro",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("donem", sa.String(length=7), nullable=False),
        sa.Column("isveren", sa.String(length=200), nullable=False),
        sa.Column("aylik_net_ucret", sa.Numeric(18, 2), nullable=False),
        sa.Column("aylik_brut_ucret", sa.Numeric(18, 2), nullable=False),
        sa.Column("kazanc_toplami", sa.Numeric(18, 2), nullable=False),
        sa.Column("yasal_kesintiler", sa.Numeric(18, 2), nullable=False),
        sa.Column("ek_kesintiler", sa.Numeric(18, 2), nullable=False),
        sa.Column("toplam_odenen", sa.Numeric(18, 2), nullable=False),
        sa.Column("kalemler", sa.JSON(), nullable=False),
        sa.Column("kaynak_sha256", sa.String(length=64), nullable=False),
        sa.Column("olusturulma_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("donem"),
        sa.UniqueConstraint("kaynak_sha256"),
    )
    op.create_index(op.f("ix_bordro_donem"), "bordro", ["donem"], unique=False)
    op.create_table(
        "ucret_bildirimi",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tur", sa.String(length=30), nullable=False),
        sa.Column("belge_tarihi", sa.DateTime(timezone=True), nullable=True),
        sa.Column("gecerlilik_tarihi", sa.DateTime(timezone=True), nullable=True),
        sa.Column("oran", sa.Numeric(8, 4), nullable=True),
        sa.Column("net_tutar", sa.Numeric(18, 2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("kaynak_sha256", sa.String(length=64), nullable=False),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("olusturulma_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kaynak_sha256"),
    )


def downgrade() -> None:
    op.drop_table("ucret_bildirimi")
    op.drop_index(op.f("ix_bordro_donem"), table_name="bordro")
    op.drop_table("bordro")
