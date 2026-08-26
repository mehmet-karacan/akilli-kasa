"""belge_ozeti tablosu

Bir ekstre yalnizca hareket satirlarindan ibaret degildir: acilis ve
kapanis bakiyesi, donem araligi, donem ici borc toplami ve asgari odeme
belgenin OZET bolumunde yazar. Parser'lar bu degerleri zaten uretiyordu
(`ParseSonucu.ozet_alanlari`) ama kalici hicbir yere yazilmiyordu ve
her import sonunda kayboluyordu.

Bu tablo o bosluğu kapatir. Yasam dongusu APPEND_ONLY'dir: belgenin
bildirdigi ozet, belge degismedigi surece degismez.

Not: Bu goc EL ILE yazilmistir. Autogenerate, `use_alter=True` ile
tanimli audit dis anahtarlarini yansitamadigi icin butun tablolarda
"eksik dis anahtar" gorur ve hepsini yeniden yaratmak ister; o cikti
kullanilmamistir.

Revision ID: c883ece5aae2
Revises: ee210d166895
Create Date: 2026-08-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.koruma import append_only_izinli_kolonlar, tetikleyici_adi

revision: str = "c883ece5aae2"
down_revision: str | None = "ee210d166895"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLO = "belge_ozeti"


def upgrade() -> None:
    op.create_table(
        TABLO,
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("kaynak_isleme_id", sa.BigInteger(), nullable=False),
        sa.Column("alanlar", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["kaynak_isleme_id"],
            ["kaynak_isleme.id"],
            name=op.f("fk_belge_ozeti_kaynak_isleme_id_kaynak_isleme"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_belge_ozeti_olusturan_kullanici_id_kullanici"),
            use_alter=True,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_belge_ozeti")),
        sa.UniqueConstraint("kaynak_isleme_id", name="uq_belge_ozeti_isleme"),
        sa.UniqueConstraint("uuid", name=op.f("uq_belge_ozeti_uuid")),
    )

    # Yasam dongusu korumasi tetikleyicisi. Koruma listesi model
    # metadata'sindan uretilir; burada elle yazilirsa sema ile koruma
    # ayrisir.
    izinli = "{" + ",".join(append_only_izinli_kolonlar(TABLO)) + "}"
    op.execute(
        f"CREATE TRIGGER {tetikleyici_adi(TABLO)} "
        f"BEFORE UPDATE OR DELETE ON {TABLO} "
        f"FOR EACH ROW EXECUTE FUNCTION v2_append_only_engeli('{izinli}');"
    )


def downgrade() -> None:
    op.execute(f"DROP TRIGGER IF EXISTS {tetikleyici_adi(TABLO)} ON {TABLO};")
    op.drop_table(TABLO)
