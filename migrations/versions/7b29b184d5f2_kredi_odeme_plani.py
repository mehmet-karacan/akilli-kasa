"""kredi_odeme_plani

Revision ID: 7b29b184d5f2
Revises: 1aa4bcec9b61
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7b29b184d5f2"
down_revision: str | None = "1aa4bcec9b61"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "kredi",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("hesap_id", sa.Integer(), nullable=False),
        sa.Column("banka", sa.String(length=100), nullable=False),
        sa.Column("referans_sonu", sa.String(length=4), nullable=False),
        sa.Column("acilis_tarihi", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kredi_tutari", sa.Numeric(18, 2), nullable=False),
        sa.Column("kalan_toplam_borc", sa.Numeric(18, 2), nullable=False),
        sa.Column("faiz_orani", sa.Numeric(8, 4), nullable=False),
        sa.Column("toplam_taksit", sa.Integer(), nullable=False),
        sa.Column("odenen_taksit", sa.Integer(), nullable=False),
        sa.Column("kaynak_sha256", sa.String(length=64), nullable=False),
        sa.Column("aktif", sa.Boolean(), nullable=False),
        sa.Column("olusturulma_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["hesap_id"], ["hesap.id"], name=op.f("fk_kredi_hesap_id_hesap")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kredi")),
        sa.UniqueConstraint("hesap_id", name=op.f("uq_kredi_hesap_id")),
        sa.UniqueConstraint("kaynak_sha256", name=op.f("uq_kredi_kaynak_sha256")),
    )
    op.create_table(
        "kredi_taksiti",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kredi_id", sa.Integer(), nullable=False),
        sa.Column("sira_no", sa.Integer(), nullable=False),
        sa.Column("taksit_tarihi", sa.DateTime(timezone=True), nullable=False),
        sa.Column("taksit_tutari", sa.Numeric(18, 2), nullable=False),
        sa.Column("anapara", sa.Numeric(18, 2), nullable=False),
        sa.Column("faiz", sa.Numeric(18, 2), nullable=False),
        sa.Column("kkdf", sa.Numeric(18, 2), nullable=False),
        sa.Column("bsmv", sa.Numeric(18, 2), nullable=False),
        sa.Column("kalan_anapara", sa.Numeric(18, 2), nullable=False),
        sa.Column("odeme_tarihi", sa.DateTime(timezone=True), nullable=True),
        sa.Column("odeme_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("durum", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["kredi_id"], ["kredi.id"], name=op.f("fk_kredi_taksiti_kredi_id_kredi")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kredi_taksiti")),
        sa.UniqueConstraint("kredi_id", "sira_no", name=op.f("uq_kredi_taksiti_sira")),
    )
    with op.batch_alter_table("kredi_taksiti", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_kredi_taksiti_taksit_tarihi"), ["taksit_tarihi"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("kredi_taksiti", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kredi_taksiti_taksit_tarihi"))
    op.drop_table("kredi_taksiti")
    op.drop_table("kredi")
