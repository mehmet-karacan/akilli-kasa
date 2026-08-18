"""Ortak kurum ve kurum birimi katalogu

Revision ID: a8c2d91e4f70
Revises: f19b2d4c6e80
Create Date: 2026-08-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a8c2d91e4f70"
down_revision: str | None = "f19b2d4c6e80"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KIMLIK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
TABLOLAR = ("kurum", "kurum_birimi")


def _tetikleyicileri_olustur() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        for tablo in TABLOLAR:
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_uuid_degismez "
                f"BEFORE UPDATE ON {tablo} FOR EACH ROW "
                "EXECUTE FUNCTION akilli_kasa_uuid_degismez()"
            )
        op.execute(
            """
            CREATE OR REPLACE FUNCTION akilli_kasa_kurum_birimi_ust_dogrula()
            RETURNS trigger AS $$
            BEGIN
                IF NEW.ust_kurum_birimi_id IS NOT NULL AND
                   (SELECT kurum_id FROM kurum_birimi
                    WHERE id = NEW.ust_kurum_birimi_id) <> NEW.kurum_id THEN
                    RAISE EXCEPTION 'ust kurum birimi farkli kuruma ait olamaz';
                END IF;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql
            """
        )
        op.execute(
            "CREATE TRIGGER trg_kurum_birimi_ust_dogrula "
            "BEFORE INSERT OR UPDATE ON kurum_birimi FOR EACH ROW "
            "EXECUTE FUNCTION akilli_kasa_kurum_birimi_ust_dogrula()"
        )
        return

    for tablo in TABLOLAR:
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_uuid_degismez "
            f"BEFORE UPDATE OF uuid ON {tablo} FOR EACH ROW "
            "WHEN OLD.uuid <> NEW.uuid BEGIN "
            "SELECT RAISE(ABORT, 'uuid degistirilemez'); END"
        )
    for eylem in ("INSERT", "UPDATE"):
        op.execute(
            f"CREATE TRIGGER trg_kurum_birimi_ust_dogrula_{eylem.lower()} "
            f"BEFORE {eylem} ON kurum_birimi FOR EACH ROW "
            "WHEN NEW.ust_kurum_birimi_id IS NOT NULL AND "
            "(SELECT kurum_id FROM kurum_birimi "
            "WHERE id = NEW.ust_kurum_birimi_id) <> NEW.kurum_id BEGIN "
            "SELECT RAISE(ABORT, 'ust kurum birimi farkli kuruma ait olamaz'); END"
        )


def upgrade() -> None:
    op.create_table(
        "kurum",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kurum_kodu", sa.String(50), nullable=False),
        sa.Column("kurum_turu", sa.String(30), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("hukuki_unvan", sa.String(250), nullable=True),
        sa.Column("kisa_ad", sa.String(150), nullable=False),
        sa.Column("ulke_kodu", sa.String(2), nullable=True),
        sa.Column("swift_bic", sa.String(11), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=False),
        sa.Column("guncellenme_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("guncelleyen_kullanici_id", KIMLIK, nullable=True),
        sa.Column("versiyon_no", sa.Integer(), nullable=False),
        sa.CheckConstraint("trim(kurum_kodu) <> ''", name="kurum_kodu_bos_degil"),
        sa.CheckConstraint("kurum_kodu = upper(kurum_kodu)", name="kurum_kodu_buyuk_harf"),
        sa.CheckConstraint(
            "kurum_turu IN ('BANKA', 'ISVEREN', 'SIGORTA', "
            "'YAN_HAK_SAGLAYICI', 'ODEME_KURULUSU', 'DIGER')",
            name="kurum_turu_gecerli",
        ),
        sa.CheckConstraint("durum IN ('AKTIF', 'PASIF', 'BIRLESTIRILDI')", name="durum_gecerli"),
        sa.CheckConstraint("trim(kisa_ad) <> ''", name="kisa_ad_bos_degil"),
        sa.CheckConstraint(
            "ulke_kodu IS NULL OR (length(ulke_kodu) = 2 AND ulke_kodu = upper(ulke_kodu))",
            name="ulke_kodu_gecerli",
        ),
        sa.CheckConstraint(
            "swift_bic IS NULL OR (length(swift_bic) IN (8, 11) AND swift_bic = upper(swift_bic))",
            name="swift_bic_gecerli",
        ),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name="fk_kurum_olusturan_kullanici",
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name="fk_kurum_guncelleyen_kullanici",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kurum"),
        sa.UniqueConstraint("kurum_kodu", name="uq_kurum_kurum_kodu"),
        sa.UniqueConstraint("uuid", name="uq_kurum_uuid"),
    )
    op.create_index(
        "uq_kurum_swift_bic_dolu",
        "kurum",
        ["swift_bic"],
        unique=True,
        sqlite_where=sa.text("swift_bic IS NOT NULL"),
        postgresql_where=sa.text("swift_bic IS NOT NULL"),
    )
    op.create_index("ix_kurum_tur_durum", "kurum", ["kurum_turu", "durum"])
    op.create_index("ix_kurum_kisa_ad", "kurum", ["kisa_ad"])

    op.create_table(
        "kurum_birimi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kurum_id", KIMLIK, nullable=False),
        sa.Column("ust_kurum_birimi_id", KIMLIK, nullable=True),
        sa.Column("birim_kodu", sa.String(50), nullable=True),
        sa.Column("birim_turu", sa.String(30), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("ad", sa.String(150), nullable=False),
        sa.Column("sehir", sa.String(100), nullable=True),
        sa.Column("ulke_kodu", sa.String(2), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=False),
        sa.Column("guncellenme_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("guncelleyen_kullanici_id", KIMLIK, nullable=True),
        sa.Column("versiyon_no", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "ust_kurum_birimi_id IS NULL OR ust_kurum_birimi_id <> id",
            name="ust_birim_kendisi_degil",
        ),
        sa.CheckConstraint(
            "birim_turu IN ('SUBE', 'ISYERI', 'GENEL_MUDURLUK', 'ORGANIZASYON', 'DIGER')",
            name="birim_turu_gecerli",
        ),
        sa.CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        sa.CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        sa.CheckConstraint(
            "ulke_kodu IS NULL OR (length(ulke_kodu) = 2 AND ulke_kodu = upper(ulke_kodu))",
            name="ulke_kodu_gecerli",
        ),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(["kurum_id"], ["kurum.id"], name="fk_birim_kurum"),
        sa.ForeignKeyConstraint(
            ["ust_kurum_birimi_id"],
            ["kurum_birimi.id"],
            name="fk_birim_ust_birim",
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name="fk_birim_olusturan_kullanici",
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name="fk_birim_guncelleyen_kullanici",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kurum_birimi"),
        sa.UniqueConstraint("kurum_id", "birim_kodu", name="uq_kurum_birimi_kurum_kod"),
        sa.UniqueConstraint("uuid", name="uq_kurum_birimi_uuid"),
    )
    op.create_index("ix_kurum_birimi_kurum_id", "kurum_birimi", ["kurum_id"])
    op.create_index(
        "ix_kurum_birimi_ust_kurum_birimi_id",
        "kurum_birimi",
        ["ust_kurum_birimi_id"],
    )
    op.create_index("ix_kurum_birimi_kurum_durum", "kurum_birimi", ["kurum_id", "durum"])
    op.create_index("ix_kurum_birimi_kurum_ad", "kurum_birimi", ["kurum_id", "ad"])
    _tetikleyicileri_olustur()


def downgrade() -> None:
    baglanti = op.get_bind()
    op.drop_table("kurum_birimi")
    if baglanti.dialect.name == "postgresql":
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_kurum_birimi_ust_dogrula()")
    op.drop_table("kurum")
