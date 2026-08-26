"""belge_ozeti uretici surumu

Platform ozeti desen registry'sine baglidir. Desen duzeltildiginde
(ornegin kart son dordu yanlis grup okundugu icin) yeni kanit
yazilabilmelidir; tablo APPEND_ONLY oldugu ve tekillik yalniz
(isleme, uretici) uzerinde durdugu icin eski hatali kanit tek satir
olarak kilitli kaliyordu.

Revision ID: e2b5d8c31f47
Revises: d1a4c7b90e12
Create Date: 2026-08-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e2b5d8c31f47"
down_revision: str | None = "d1a4c7b90e12"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "belge_ozeti",
        sa.Column("uretici_surumu", sa.String(length=30), nullable=False, server_default="1.0"),
    )
    op.drop_constraint("uq_belge_ozeti_isleme_uretici", "belge_ozeti", type_="unique")
    op.create_unique_constraint(
        "uq_belge_ozeti_isleme_uretici_surum",
        "belge_ozeti",
        ["kaynak_isleme_id", "uretici", "uretici_surumu"],
    )
    op.alter_column("belge_ozeti", "uretici_surumu", server_default=None)


def downgrade() -> None:
    op.drop_constraint("uq_belge_ozeti_isleme_uretici_surum", "belge_ozeti", type_="unique")
    op.create_unique_constraint(
        "uq_belge_ozeti_isleme_uretici", "belge_ozeti", ["kaynak_isleme_id", "uretici"]
    )
    op.drop_column("belge_ozeti", "uretici_surumu")
