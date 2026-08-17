"""D2 kisi borcu ve tarihli degerleme modeli

Revision ID: f19b2d4c6e80
Revises: ecb6b2958ff8
Create Date: 2026-08-17
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f19b2d4c6e80"
down_revision: str | None = "ecb6b2958ff8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KIMLIK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
SEED_NAMESPACE = uuid.UUID("a489b0cc-f266-4f78-9073-97a2bd6d693e")
TABLOLAR = (
    "deger_birimi",
    "kisi_borc_iliskisi",
    "kisi_borc_kullandirimi",
    "kisi_borc_odeme_olayi",
    "kisi_borc_degerleme_goruntusu",
)
APPEND_ONLY_TABLOLAR = (
    "kisi_borc_kullandirimi",
    "kisi_borc_odeme_olayi",
    "kisi_borc_degerleme_goruntusu",
)


def _uuid_ve_append_only_tetikleyicileri_olustur() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        for tablo in TABLOLAR:
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_uuid_degismez "
                f"BEFORE UPDATE ON {tablo} FOR EACH ROW "
                "EXECUTE FUNCTION akilli_kasa_uuid_degismez()"
            )
        for tablo in APPEND_ONLY_TABLOLAR:
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_append_only "
                f"BEFORE UPDATE OR DELETE ON {tablo} FOR EACH ROW "
                "EXECUTE FUNCTION akilli_kasa_append_only()"
            )
        return

    for tablo in TABLOLAR:
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_uuid_degismez "
            f"BEFORE UPDATE OF uuid ON {tablo} FOR EACH ROW "
            "WHEN OLD.uuid <> NEW.uuid BEGIN "
            "SELECT RAISE(ABORT, 'uuid degistirilemez'); END"
        )
    for tablo in APPEND_ONLY_TABLOLAR:
        for eylem in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_append_only_{eylem.lower()} "
                f"BEFORE {eylem} ON {tablo} FOR EACH ROW BEGIN "
                "SELECT RAISE(ABORT, 'append-only tablo degistirilemez'); END"
            )


def _ana_birim_tetikleyicileri_olustur() -> None:
    baglanti = op.get_bind()
    alanlar = {
        "kisi_borc_kullandirimi": "deger_birimi_id",
        "kisi_borc_odeme_olayi": "anapara_deger_birimi_id",
        "kisi_borc_degerleme_goruntusu": "deger_birimi_id",
    }
    if baglanti.dialect.name == "postgresql":
        for tablo, alan in alanlar.items():
            op.execute(
                f"""
                CREATE OR REPLACE FUNCTION akilli_kasa_{tablo}_birim_dogrula()
                RETURNS trigger AS $$
                BEGIN
                    IF (SELECT deger_birimi_id FROM kisi_borc_iliskisi
                        WHERE id = NEW.kisi_borc_iliskisi_id) <> NEW.{alan} THEN
                        RAISE EXCEPTION 'ana borc birimi iliskiyle uyusmuyor';
                    END IF;
                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql
                """
            )
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_birim_dogrula "
                f"BEFORE INSERT OR UPDATE ON {tablo} FOR EACH ROW "
                f"EXECUTE FUNCTION akilli_kasa_{tablo}_birim_dogrula()"
            )
        return

    for tablo, alan in alanlar.items():
        for eylem in ("INSERT", "UPDATE"):
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_birim_dogrula_{eylem.lower()} "
                f"BEFORE {eylem} ON {tablo} FOR EACH ROW "
                "WHEN (SELECT deger_birimi_id FROM kisi_borc_iliskisi "
                f"WHERE id = NEW.kisi_borc_iliskisi_id) <> NEW.{alan} BEGIN "
                "SELECT RAISE(ABORT, 'ana borc birimi iliskiyle uyusmuyor'); END"
            )


def _deger_birimlerini_ekle() -> None:
    baglanti = op.get_bind()
    bootstrap_id = baglanti.execute(
        sa.text("SELECT id FROM kullanici WHERE kullanici_adi = 'system-bootstrap'")
    ).scalar_one()
    tablo = sa.table(
        "deger_birimi",
        sa.column("kod", sa.String),
        sa.column("tur", sa.String),
        sa.column("ad", sa.String),
        sa.column("olcu_birimi", sa.String),
        sa.column("ondalik_hassasiyeti", sa.Integer),
        sa.column("aktif_mi", sa.Boolean),
        sa.column("uuid", sa.Uuid),
        sa.column("olusturan_kullanici_id", KIMLIK),
        sa.column("versiyon_no", sa.Integer),
    )
    birimler = (
        ("TRY", "PARA", "Turk Lirasi", "para", 2),
        ("USD", "PARA", "ABD Dolari", "para", 2),
        ("EUR", "PARA", "Euro", "para", 2),
        ("XAU_GRAM", "ALTIN", "Gram Altin", "gram", 8),
        ("XAU_CEYREK", "ALTIN", "Ceyrek Altin", "adet", 8),
        ("XAU_YARIM", "ALTIN", "Yarim Altin", "adet", 8),
        ("XAU_TAM", "ALTIN", "Tam Altin", "adet", 8),
    )
    for kod, tur, ad, olcu_birimi, hassasiyet in birimler:
        baglanti.execute(
            tablo.insert().values(
                kod=kod,
                tur=tur,
                ad=ad,
                olcu_birimi=olcu_birimi,
                ondalik_hassasiyeti=hassasiyet,
                aktif_mi=True,
                uuid=uuid.uuid5(SEED_NAMESPACE, f"deger-birimi:{kod}"),
                olusturan_kullanici_id=bootstrap_id,
                versiyon_no=1,
            )
        )


def upgrade() -> None:
    op.create_table(
        "deger_birimi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kod", sa.String(20), nullable=False),
        sa.Column("tur", sa.String(20), nullable=False),
        sa.Column("ad", sa.String(100), nullable=False),
        sa.Column("olcu_birimi", sa.String(30), nullable=False),
        sa.Column("ondalik_hassasiyeti", sa.Integer(), nullable=False),
        sa.Column("aktif_mi", sa.Boolean(), nullable=False),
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
        sa.CheckConstraint("tur IN ('PARA', 'ALTIN')", name="tur_gecerli"),
        sa.CheckConstraint("ondalik_hassasiyeti BETWEEN 0 AND 8", name="hassasiyet_gecerli"),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_deger_birimi_olusturan"
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name="fk_deger_birimi_guncelleyen",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_deger_birimi"),
        sa.UniqueConstraint("kod", name="uq_deger_birimi_kod"),
        sa.UniqueConstraint("uuid", name="uq_deger_birimi_uuid"),
    )

    op.create_table(
        "kisi_borc_iliskisi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("alacakli_kisi_id", KIMLIK, nullable=False),
        sa.Column("borclu_kisi_id", KIMLIK, nullable=False),
        sa.Column("deger_birimi_id", KIMLIK, nullable=False),
        sa.Column("sozlesme_turu", sa.String(20), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("baslangic_tarihi", sa.Date(), nullable=False),
        sa.Column("planlanan_vade_tarihi", sa.Date(), nullable=True),
        sa.Column("gercek_kapanis_tarihi", sa.Date(), nullable=True),
        sa.Column("faiz_turu", sa.String(20), nullable=True),
        sa.Column("faiz_orani", sa.Numeric(12, 8), nullable=True),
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
        sa.CheckConstraint("alacakli_kisi_id <> borclu_kisi_id", name="taraflar_farkli"),
        sa.CheckConstraint(
            "sozlesme_turu IN ('SOZLU', 'YAZILI', 'DIJITAL_KAYIT')",
            name="sozlesme_turu_gecerli",
        ),
        sa.CheckConstraint(
            "durum IN ('ACIK', 'KAPANDI', 'IPTAL', 'UYUSMAZLIK')", name="durum_gecerli"
        ),
        sa.CheckConstraint(
            "faiz_turu IS NULL OR faiz_turu IN ('FAIZSIZ', 'SABIT', 'DEGISKEN')",
            name="faiz_turu_gecerli",
        ),
        sa.CheckConstraint(
            "planlanan_vade_tarihi IS NULL OR planlanan_vade_tarihi >= baslangic_tarihi",
            name="vade_gecerli",
        ),
        sa.CheckConstraint(
            "gercek_kapanis_tarihi IS NULL OR gercek_kapanis_tarihi >= baslangic_tarihi",
            name="kapanis_gecerli",
        ),
        sa.CheckConstraint(
            "(durum = 'KAPANDI' AND gercek_kapanis_tarihi IS NOT NULL) OR durum <> 'KAPANDI'",
            name="kapali_durum_gecerli",
        ),
        sa.CheckConstraint("faiz_orani IS NULL OR faiz_orani >= 0", name="faiz_orani_gecerli"),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(["alacakli_kisi_id"], ["kisi.id"], name="fk_borc_alacakli"),
        sa.ForeignKeyConstraint(["borclu_kisi_id"], ["kisi.id"], name="fk_borc_borclu"),
        sa.ForeignKeyConstraint(
            ["deger_birimi_id"], ["deger_birimi.id"], name="fk_borc_deger_birimi"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_borc_olusturan"
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"], ["kullanici.id"], name="fk_borc_guncelleyen"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kisi_borc_iliskisi"),
        sa.UniqueConstraint("uuid", name="uq_kisi_borc_iliskisi_uuid"),
    )
    op.create_index(
        "ix_kisi_borc_iliskisi_alacakli_kisi_id",
        "kisi_borc_iliskisi",
        ["alacakli_kisi_id"],
    )
    op.create_index(
        "ix_kisi_borc_iliskisi_borclu_kisi_id", "kisi_borc_iliskisi", ["borclu_kisi_id"]
    )
    op.create_index(
        "ix_kisi_borc_iliskisi_deger_birimi_id",
        "kisi_borc_iliskisi",
        ["deger_birimi_id"],
    )
    op.create_index(
        "ix_kisi_borc_iliskisi_taraf_durum",
        "kisi_borc_iliskisi",
        ["alacakli_kisi_id", "borclu_kisi_id", "durum"],
    )

    op.create_table(
        "kisi_borc_kullandirimi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kisi_borc_iliskisi_id", KIMLIK, nullable=False),
        sa.Column("islem_id", KIMLIK, nullable=True),
        sa.Column("kaynak_dosya_id", KIMLIK, nullable=True),
        sa.Column("kullandirim_turu", sa.String(20), nullable=False),
        sa.Column("kullandirim_tarihi", sa.Date(), nullable=False),
        sa.Column("miktar", sa.Numeric(24, 8), nullable=False),
        sa.Column("deger_birimi_id", KIMLIK, nullable=False),
        sa.Column("tl_birim_kuru_fiyati", sa.Numeric(24, 10), nullable=True),
        sa.Column("tl_karsiligi", sa.Numeric(18, 2), nullable=True),
        sa.Column("kur_fiyat_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("kur_fiyat_kaynagi", sa.String(100), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=False),
        sa.CheckConstraint("kullandirim_turu IN ('ILK', 'EK')", name="tur_gecerli"),
        sa.CheckConstraint("miktar > 0", name="miktar_pozitif"),
        sa.CheckConstraint(
            "(tl_birim_kuru_fiyati IS NULL AND tl_karsiligi IS NULL AND "
            "kur_fiyat_zamani IS NULL AND kur_fiyat_kaynagi IS NULL) OR "
            "(tl_birim_kuru_fiyati > 0 AND tl_karsiligi >= 0 AND "
            "kur_fiyat_zamani IS NOT NULL AND kur_fiyat_kaynagi IS NOT NULL)",
            name="degerleme_butunlugu",
        ),
        sa.ForeignKeyConstraint(
            ["kisi_borc_iliskisi_id"], ["kisi_borc_iliskisi.id"], name="fk_kullandirim_borc"
        ),
        sa.ForeignKeyConstraint(["islem_id"], ["islem.id"], name="fk_kullandirim_islem"),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"], ["kaynak_dosya.id"], name="fk_kullandirim_kaynak"
        ),
        sa.ForeignKeyConstraint(
            ["deger_birimi_id"], ["deger_birimi.id"], name="fk_kullandirim_birim"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_kullandirim_olusturan"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kisi_borc_kullandirimi"),
        sa.UniqueConstraint("uuid", name="uq_kisi_borc_kullandirimi_uuid"),
    )
    op.create_index(
        "ix_kisi_borc_kullandirimi_kisi_borc_iliskisi_id",
        "kisi_borc_kullandirimi",
        ["kisi_borc_iliskisi_id"],
    )
    op.create_index("ix_kisi_borc_kullandirimi_islem_id", "kisi_borc_kullandirimi", ["islem_id"])
    op.create_index(
        "ix_kisi_borc_kullandirimi_kullandirim_tarihi",
        "kisi_borc_kullandirimi",
        ["kullandirim_tarihi"],
    )

    op.create_table(
        "kisi_borc_odeme_olayi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kisi_borc_iliskisi_id", KIMLIK, nullable=False),
        sa.Column("islem_id", KIMLIK, nullable=True),
        sa.Column("kaynak_dosya_id", KIMLIK, nullable=True),
        sa.Column("odeme_tarihi", sa.Date(), nullable=False),
        sa.Column("odenen_miktar", sa.Numeric(24, 8), nullable=False),
        sa.Column("odeme_deger_birimi_id", KIMLIK, nullable=False),
        sa.Column("anapara_karsiligi_miktar", sa.Numeric(24, 8), nullable=False),
        sa.Column("anapara_deger_birimi_id", KIMLIK, nullable=False),
        sa.Column("tl_birim_kuru_fiyati", sa.Numeric(24, 10), nullable=True),
        sa.Column("tl_karsiligi", sa.Numeric(18, 2), nullable=True),
        sa.Column("kur_fiyat_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("kur_fiyat_kaynagi", sa.String(100), nullable=True),
        sa.Column("odeme_turu", sa.String(20), nullable=False),
        sa.Column("mutabakat_durumu", sa.String(20), nullable=False),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=False),
        sa.CheckConstraint("odenen_miktar > 0", name="odenen_miktar_pozitif"),
        sa.CheckConstraint("anapara_karsiligi_miktar > 0", name="anapara_miktari_pozitif"),
        sa.CheckConstraint(
            "odeme_turu IN ('NORMAL', 'KISMI', 'NIHAI', 'TERS_KAYIT')",
            name="odeme_turu_gecerli",
        ),
        sa.CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name="mutabakat_durumu_gecerli",
        ),
        sa.CheckConstraint(
            "(tl_birim_kuru_fiyati IS NULL AND tl_karsiligi IS NULL AND "
            "kur_fiyat_zamani IS NULL AND kur_fiyat_kaynagi IS NULL) OR "
            "(tl_birim_kuru_fiyati > 0 AND tl_karsiligi >= 0 AND "
            "kur_fiyat_zamani IS NOT NULL AND kur_fiyat_kaynagi IS NOT NULL)",
            name="degerleme_butunlugu",
        ),
        sa.ForeignKeyConstraint(
            ["kisi_borc_iliskisi_id"], ["kisi_borc_iliskisi.id"], name="fk_odeme_borc"
        ),
        sa.ForeignKeyConstraint(["islem_id"], ["islem.id"], name="fk_odeme_islem"),
        sa.ForeignKeyConstraint(["kaynak_dosya_id"], ["kaynak_dosya.id"], name="fk_odeme_kaynak"),
        sa.ForeignKeyConstraint(
            ["odeme_deger_birimi_id"], ["deger_birimi.id"], name="fk_odeme_birimi"
        ),
        sa.ForeignKeyConstraint(
            ["anapara_deger_birimi_id"], ["deger_birimi.id"], name="fk_odeme_anapara_birimi"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_odeme_olusturan"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kisi_borc_odeme_olayi"),
        sa.UniqueConstraint("uuid", name="uq_kisi_borc_odeme_olayi_uuid"),
    )
    op.create_index(
        "ix_kisi_borc_odeme_olayi_kisi_borc_iliskisi_id",
        "kisi_borc_odeme_olayi",
        ["kisi_borc_iliskisi_id"],
    )
    op.create_index("ix_kisi_borc_odeme_olayi_islem_id", "kisi_borc_odeme_olayi", ["islem_id"])
    op.create_index(
        "ix_kisi_borc_odeme_olayi_odeme_tarihi", "kisi_borc_odeme_olayi", ["odeme_tarihi"]
    )

    op.create_table(
        "kisi_borc_degerleme_goruntusu",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kisi_borc_iliskisi_id", KIMLIK, nullable=False),
        sa.Column("kaynak_dosya_id", KIMLIK, nullable=True),
        sa.Column("degerleme_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kalan_miktar", sa.Numeric(24, 8), nullable=False),
        sa.Column("deger_birimi_id", KIMLIK, nullable=False),
        sa.Column("tl_birim_kuru_fiyati", sa.Numeric(24, 10), nullable=False),
        sa.Column("tl_karsiligi", sa.Numeric(18, 2), nullable=False),
        sa.Column("kur_fiyat_kaynagi", sa.String(100), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=False),
        sa.CheckConstraint("kalan_miktar >= 0", name="kalan_miktar_gecerli"),
        sa.CheckConstraint("tl_birim_kuru_fiyati > 0", name="kur_fiyat_pozitif"),
        sa.CheckConstraint("tl_karsiligi >= 0", name="tl_karsiligi_gecerli"),
        sa.ForeignKeyConstraint(
            ["kisi_borc_iliskisi_id"],
            ["kisi_borc_iliskisi.id"],
            name="fk_degerleme_borc",
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"], ["kaynak_dosya.id"], name="fk_degerleme_kaynak"
        ),
        sa.ForeignKeyConstraint(
            ["deger_birimi_id"], ["deger_birimi.id"], name="fk_degerleme_birimi"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_degerleme_olusturan"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_kisi_borc_degerleme_goruntusu"),
        sa.UniqueConstraint(
            "kisi_borc_iliskisi_id",
            "degerleme_zamani",
            "kur_fiyat_kaynagi",
            name="uq_kisi_borc_degerleme_kaynak",
        ),
        sa.UniqueConstraint("uuid", name="uq_kisi_borc_degerleme_goruntusu_uuid"),
    )
    op.create_index(
        "ix_kisi_borc_degerleme_goruntusu_kisi_borc_iliskisi_id",
        "kisi_borc_degerleme_goruntusu",
        ["kisi_borc_iliskisi_id"],
    )
    op.create_index(
        "ix_kisi_borc_degerleme_goruntusu_degerleme_zamani",
        "kisi_borc_degerleme_goruntusu",
        ["degerleme_zamani"],
    )

    _deger_birimlerini_ekle()
    _uuid_ve_append_only_tetikleyicileri_olustur()
    _ana_birim_tetikleyicileri_olustur()


def downgrade() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        for tablo in APPEND_ONLY_TABLOLAR:
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_birim_dogrula ON {tablo}")
            op.execute(f"DROP FUNCTION IF EXISTS akilli_kasa_{tablo}_birim_dogrula()")
        for tablo in APPEND_ONLY_TABLOLAR:
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_append_only ON {tablo}")
        for tablo in TABLOLAR:
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_uuid_degismez ON {tablo}")
    else:
        for tablo in APPEND_ONLY_TABLOLAR:
            for eylem in ("insert", "update"):
                op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_birim_dogrula_{eylem}")
        for tablo in APPEND_ONLY_TABLOLAR:
            for eylem in ("update", "delete"):
                op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_append_only_{eylem}")
        for tablo in TABLOLAR:
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_uuid_degismez")

    for tablo in reversed(TABLOLAR):
        op.drop_table(tablo)
