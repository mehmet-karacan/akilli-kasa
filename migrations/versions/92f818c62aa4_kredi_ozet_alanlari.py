"""kredi_ozet_alanlari

Revision ID: 92f818c62aa4
Revises: 7b29b184d5f2
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "92f818c62aa4"
down_revision: str | None = "7b29b184d5f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("kredi", schema=None) as batch_op:
        batch_op.add_column(sa.Column("taksit_tutari", sa.Numeric(18, 2), nullable=True))
        batch_op.add_column(
            sa.Column("sonraki_taksit_tarihi", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("bitis_tarihi", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("blokeli_tutar", sa.Numeric(18, 2), nullable=True))
        batch_op.add_column(
            sa.Column("bloke_cozulme_tarihi", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("kapama_tutari", sa.Numeric(18, 2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("kredi", schema=None) as batch_op:
        batch_op.drop_column("kapama_tutari")
        batch_op.drop_column("bloke_cozulme_tarihi")
        batch_op.drop_column("blokeli_tutar")
        batch_op.drop_column("bitis_tarihi")
        batch_op.drop_column("sonraki_taksit_tarihi")
        batch_op.drop_column("taksit_tutari")
