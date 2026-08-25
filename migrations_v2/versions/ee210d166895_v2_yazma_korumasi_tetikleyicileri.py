"""V2 yazma korumasi tetikleyicileri

IMMUTABLE ve APPEND_ONLY yasam dongusu siniflari veritabani seviyesinde
uygulanir; uygulama katmani tek savunma katmani degildir
(veri modeli bolum 1.4, gecis plani G1.9 ve G1.10).

Ayrica NON_FINANCIAL_ARCHIVE ve ICE_AKTARILMAYACAK politikali belgelerin
canonical islem uretmesi engellenir (import sozlesmesi 2.2).

Tetikleyici listesi model metadata'sindan uretilir; boylece sema ile
koruma listesi ayrisamaz.

Revision ID: ee210d166895
Revises: 3b627561e8a5
Create Date: 2026-08-26
"""

from collections.abc import Sequence

from alembic import op

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.koruma import kaldirma_ifadeleri, kurulum_ifadeleri

revision: str = "ee210d166895"
down_revision: str | None = "3b627561e8a5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for ifade in kurulum_ifadeleri():
        op.execute(ifade)


def downgrade() -> None:
    for ifade in kaldirma_ifadeleri():
        op.execute(ifade)
