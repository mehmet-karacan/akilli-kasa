"""belge_ozeti uretici ayrimi

Belgenin ozeti iki farkli kaynaktan gelir ve ikisinin YASAM DONGUSU
FARKLIDIR:

- PARSER ozeti belgenin kendi bildirdigi degerlerdir ve
  `kaynak_isleme.ozet_hash` determinizm kapisina baglidir; ancak parser
  surumu degisince yeniden uretilir.
- PLATFORM ozeti her belge ailesinde ayni sekilde cikarilan kanittir
  (urun referans HMAC'i gibi) ve parser'a bagli degildir.

Ikisi tek satirda tutulunca platform kanitini sonradan eklemek icin
parser surumunu SAHTE YERE yukseltmek gerekiyordu; tablo APPEND_ONLY
oldugu icin mevcut satira eklemek de mumkun degil.

Revision ID: d1a4c7b90e12
Revises: c883ece5aae2
Create Date: 2026-08-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d1a4c7b90e12"
down_revision: str | None = "c883ece5aae2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "belge_ozeti",
        sa.Column("uretici", sa.String(length=20), nullable=False, server_default="PARSER"),
    )
    op.create_check_constraint(
        "ck_belge_ozeti_uretici_gecerli",
        "belge_ozeti",
        "uretici IN ('PARSER', 'PLATFORM')",
    )
    op.drop_constraint("uq_belge_ozeti_isleme", "belge_ozeti", type_="unique")
    op.create_unique_constraint(
        "uq_belge_ozeti_isleme_uretici", "belge_ozeti", ["kaynak_isleme_id", "uretici"]
    )
    op.alter_column("belge_ozeti", "uretici", server_default=None)


def downgrade() -> None:
    op.execute("DELETE FROM belge_ozeti WHERE uretici = 'PLATFORM'")
    op.drop_constraint("uq_belge_ozeti_isleme_uretici", "belge_ozeti", type_="unique")
    op.create_unique_constraint("uq_belge_ozeti_isleme", "belge_ozeti", ["kaynak_isleme_id"])
    op.drop_constraint("ck_belge_ozeti_uretici_gecerli", "belge_ozeti", type_="check")
    op.drop_column("belge_ozeti", "uretici")
