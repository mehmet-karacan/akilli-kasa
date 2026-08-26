"""kredi_plan_taksiti kaynak bagi

Plan taksidi bir kaynak satirindan turer ve kendisinden de yukumluluk
vadesi turer. Bu bag olmadan kanit zinciri ORTADA KOPAR: uretilen vade,
kaynagina kadar izlenemez.

Eksigi gercek veride invariant G7.8 (kanitsiz yukumluluk donemi)
yakaladi: 23 vade uretildi ve hicbiri kaynagina baglanamiyordu.

Revision ID: f3c9a1d47b28
Revises: e2b5d8c31f47
Create Date: 2026-08-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f3c9a1d47b28"
down_revision: str | None = "e2b5d8c31f47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "kredi_plan_taksiti",
        sa.Column("kaynak_kayit_id", sa.BigInteger(), nullable=True),
    )
    op.create_foreign_key(
        "fk_kredi_plan_taksiti_kaynak_kayit_id_kaynak_kayit",
        "kredi_plan_taksiti",
        "kaynak_kayit",
        ["kaynak_kayit_id"],
        ["id"],
    )
    op.create_index(
        "ix_kredi_plan_taksiti_kaynak_kayit_id",
        "kredi_plan_taksiti",
        ["kaynak_kayit_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_kredi_plan_taksiti_kaynak_kayit_id", table_name="kredi_plan_taksiti")
    op.drop_constraint(
        "fk_kredi_plan_taksiti_kaynak_kayit_id_kaynak_kayit",
        "kredi_plan_taksiti",
        type_="foreignkey",
    )
    op.drop_column("kredi_plan_taksiti", "kaynak_kayit_id")
