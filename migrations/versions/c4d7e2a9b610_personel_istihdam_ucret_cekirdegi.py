"""Personel, istihdam, ucret sozlesmesi ve yan hak cekirdegi

Revision ID: c4d7e2a9b610
Revises: a8c2d91e4f70
Create Date: 2026-08-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4d7e2a9b610"
down_revision: str | None = "a8c2d91e4f70"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KIMLIK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
TABLOLAR = ("personel", "istihdam", "ucret_sozlesmesi", "yan_hak_tanimi")


def _postgresql_tetikleyicileri_olustur() -> None:
    for tablo in TABLOLAR:
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_uuid_degismez "
            f"BEFORE UPDATE ON {tablo} FOR EACH ROW "
            "EXECUTE FUNCTION akilli_kasa_uuid_degismez()"
        )

    op.execute(
        """
        CREATE FUNCTION akilli_kasa_istihdam_birim_dogrula()
        RETURNS trigger AS $$
        BEGIN
            IF NEW.kurum_birimi_id IS NOT NULL AND
               (SELECT kurum_id FROM kurum_birimi WHERE id = NEW.kurum_birimi_id)
                   <> NEW.isveren_kurum_id THEN
                RAISE EXCEPTION 'kurum birimi isveren kurumuna ait olmalidir';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_istihdam_birim_dogrula "
        "BEFORE INSERT OR UPDATE ON istihdam FOR EACH ROW "
        "EXECUTE FUNCTION akilli_kasa_istihdam_birim_dogrula()"
    )
    op.execute(
        """
        CREATE FUNCTION akilli_kasa_istihdam_cakisma_dogrula()
        RETURNS trigger AS $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM istihdam eski
                WHERE eski.id <> COALESCE(NEW.id, -1)
                  AND eski.personel_id = NEW.personel_id
                  AND eski.isveren_kurum_id = NEW.isveren_kurum_id
                  AND NEW.baslangic_tarihi <= COALESCE(eski.bitis_tarihi, DATE '9999-12-31')
                  AND eski.baslangic_tarihi <= COALESCE(NEW.bitis_tarihi, DATE '9999-12-31')
            ) THEN
                RAISE EXCEPTION 'ayni personel ve isveren icin istihdam araligi cakismasi';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_istihdam_cakisma_dogrula "
        "BEFORE INSERT OR UPDATE ON istihdam FOR EACH ROW "
        "EXECUTE FUNCTION akilli_kasa_istihdam_cakisma_dogrula()"
    )
    op.execute(
        """
        CREATE FUNCTION akilli_kasa_ucret_sozlesmesi_dogrula()
        RETURNS trigger AS $$
        BEGIN
            IF NEW.yerine_gectigi_ucret_sozlesmesi_id IS NOT NULL AND
               (NEW.yerine_gectigi_ucret_sozlesmesi_id = NEW.id OR
                (SELECT istihdam_id FROM ucret_sozlesmesi
                 WHERE id = NEW.yerine_gectigi_ucret_sozlesmesi_id) <> NEW.istihdam_id) THEN
                RAISE EXCEPTION 'yerine gecilen ucret sozlesmesi ayni istihdamda olmalidir';
            END IF;
            IF NEW.durum = 'ONAYLANDI' AND EXISTS (
                SELECT 1 FROM ucret_sozlesmesi eski
                WHERE eski.id <> COALESCE(NEW.id, -1)
                  AND eski.istihdam_id = NEW.istihdam_id
                  AND eski.durum = 'ONAYLANDI'
                  AND NEW.gecerlilik_baslangic_tarihi <=
                      COALESCE(eski.gecerlilik_bitis_tarihi, DATE '9999-12-31')
                  AND eski.gecerlilik_baslangic_tarihi <=
                      COALESCE(NEW.gecerlilik_bitis_tarihi, DATE '9999-12-31')
            ) THEN
                RAISE EXCEPTION 'onayli ucret sozlesmesi araligi cakismasi';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_ucret_sozlesmesi_dogrula "
        "BEFORE INSERT OR UPDATE ON ucret_sozlesmesi FOR EACH ROW "
        "EXECUTE FUNCTION akilli_kasa_ucret_sozlesmesi_dogrula()"
    )
    op.execute(
        """
        CREATE FUNCTION akilli_kasa_yan_hak_cakisma_dogrula()
        RETURNS trigger AS $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM yan_hak_tanimi eski
                WHERE eski.id <> COALESCE(NEW.id, -1)
                  AND eski.istihdam_id = NEW.istihdam_id
                  AND eski.yan_hak_kodu = NEW.yan_hak_kodu
                  AND NEW.gecerlilik_baslangic_tarihi <=
                      COALESCE(eski.gecerlilik_bitis_tarihi, DATE '9999-12-31')
                  AND eski.gecerlilik_baslangic_tarihi <=
                      COALESCE(NEW.gecerlilik_bitis_tarihi, DATE '9999-12-31')
            ) THEN
                RAISE EXCEPTION 'yan hak gecerlilik araligi cakismasi';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_yan_hak_cakisma_dogrula "
        "BEFORE INSERT OR UPDATE ON yan_hak_tanimi FOR EACH ROW "
        "EXECUTE FUNCTION akilli_kasa_yan_hak_cakisma_dogrula()"
    )


def _sqlite_tetikleyicileri_olustur() -> None:
    for tablo in TABLOLAR:
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_uuid_degismez "
            f"BEFORE UPDATE OF uuid ON {tablo} FOR EACH ROW "
            "WHEN OLD.uuid <> NEW.uuid BEGIN "
            "SELECT RAISE(ABORT, 'uuid degistirilemez'); END"
        )

    for eylem in ("INSERT", "UPDATE"):
        ek = eylem.lower()
        op.execute(
            f"CREATE TRIGGER trg_istihdam_birim_dogrula_{ek} "
            f"BEFORE {eylem} ON istihdam FOR EACH ROW "
            "WHEN NEW.kurum_birimi_id IS NOT NULL AND "
            "(SELECT kurum_id FROM kurum_birimi WHERE id = NEW.kurum_birimi_id) "
            "<> NEW.isveren_kurum_id BEGIN "
            "SELECT RAISE(ABORT, 'kurum birimi isveren kurumuna ait olmalidir'); END"
        )
        op.execute(
            f"CREATE TRIGGER trg_istihdam_cakisma_dogrula_{ek} "
            f"BEFORE {eylem} ON istihdam FOR EACH ROW WHEN EXISTS ("
            "SELECT 1 FROM istihdam eski "
            "WHERE eski.id <> COALESCE(NEW.id, -1) "
            "AND eski.personel_id = NEW.personel_id "
            "AND eski.isveren_kurum_id = NEW.isveren_kurum_id "
            "AND NEW.baslangic_tarihi <= COALESCE(eski.bitis_tarihi, '9999-12-31') "
            "AND eski.baslangic_tarihi <= COALESCE(NEW.bitis_tarihi, '9999-12-31')"
            ") BEGIN SELECT RAISE(ABORT, "
            "'ayni personel ve isveren icin istihdam araligi cakismasi'); END"
        )
        op.execute(
            f"CREATE TRIGGER trg_ucret_sozlesmesi_dogrula_{ek} "
            f"BEFORE {eylem} ON ucret_sozlesmesi FOR EACH ROW WHEN "
            "(NEW.yerine_gectigi_ucret_sozlesmesi_id IS NOT NULL AND ("
            "NEW.yerine_gectigi_ucret_sozlesmesi_id = NEW.id OR "
            "(SELECT istihdam_id FROM ucret_sozlesmesi "
            "WHERE id = NEW.yerine_gectigi_ucret_sozlesmesi_id) <> NEW.istihdam_id)) "
            "OR (NEW.durum = 'ONAYLANDI' AND EXISTS ("
            "SELECT 1 FROM ucret_sozlesmesi eski "
            "WHERE eski.id <> COALESCE(NEW.id, -1) "
            "AND eski.istihdam_id = NEW.istihdam_id "
            "AND eski.durum = 'ONAYLANDI' "
            "AND NEW.gecerlilik_baslangic_tarihi <= "
            "COALESCE(eski.gecerlilik_bitis_tarihi, '9999-12-31') "
            "AND eski.gecerlilik_baslangic_tarihi <= "
            "COALESCE(NEW.gecerlilik_bitis_tarihi, '9999-12-31'))) "
            "BEGIN SELECT RAISE(ABORT, 'ucret sozlesmesi gecersiz veya cakismali'); END"
        )
        op.execute(
            f"CREATE TRIGGER trg_yan_hak_cakisma_dogrula_{ek} "
            f"BEFORE {eylem} ON yan_hak_tanimi FOR EACH ROW WHEN EXISTS ("
            "SELECT 1 FROM yan_hak_tanimi eski "
            "WHERE eski.id <> COALESCE(NEW.id, -1) "
            "AND eski.istihdam_id = NEW.istihdam_id "
            "AND eski.yan_hak_kodu = NEW.yan_hak_kodu "
            "AND NEW.gecerlilik_baslangic_tarihi <= "
            "COALESCE(eski.gecerlilik_bitis_tarihi, '9999-12-31') "
            "AND eski.gecerlilik_baslangic_tarihi <= "
            "COALESCE(NEW.gecerlilik_bitis_tarihi, '9999-12-31')"
            ") BEGIN SELECT RAISE(ABORT, 'yan hak gecerlilik araligi cakismasi'); END"
        )


def _tetikleyicileri_olustur() -> None:
    if op.get_bind().dialect.name == "postgresql":
        _postgresql_tetikleyicileri_olustur()
    else:
        _sqlite_tetikleyicileri_olustur()


def upgrade() -> None:
    op.create_table(
        "personel",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kisi_id", KIMLIK, nullable=False),
        sa.Column("personel_kodu", sa.String(80), nullable=True),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("ilk_ise_giris_tarihi", sa.Date(), nullable=True),
        sa.Column("son_isten_ayrilis_tarihi", sa.Date(), nullable=True),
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
        sa.CheckConstraint("durum IN ('AKTIF', 'PASIF')", name="durum_gecerli"),
        sa.CheckConstraint(
            "personel_kodu IS NULL OR trim(personel_kodu) <> ''", name="personel_kodu_bos_degil"
        ),
        sa.CheckConstraint(
            "son_isten_ayrilis_tarihi IS NULL OR ilk_ise_giris_tarihi IS NULL OR "
            "son_isten_ayrilis_tarihi >= ilk_ise_giris_tarihi",
            name="tarih_araligi_gecerli",
        ),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(["kisi_id"], ["kisi.id"], name="fk_personel_kisi"),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_personel_olusturan"
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"], ["kullanici.id"], name="fk_personel_guncelleyen"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_personel"),
        sa.UniqueConstraint("kisi_id", name="uq_personel_kisi"),
        sa.UniqueConstraint("personel_kodu", name="uq_personel_kodu"),
        sa.UniqueConstraint("uuid", name="uq_personel_uuid"),
    )
    op.create_index("ix_personel_olusturan", "personel", ["olusturan_kullanici_id"])
    op.create_index("ix_personel_guncelleyen", "personel", ["guncelleyen_kullanici_id"])

    op.create_table(
        "istihdam",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("personel_id", KIMLIK, nullable=False),
        sa.Column("isveren_kurum_id", KIMLIK, nullable=False),
        sa.Column("kurum_birimi_id", KIMLIK, nullable=True),
        sa.Column("istihdam_referansi", sa.String(100), nullable=True),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("baslangic_tarihi", sa.Date(), nullable=False),
        sa.Column("bitis_tarihi", sa.Date(), nullable=True),
        sa.Column("unvan", sa.String(150), nullable=True),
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
            "durum IN ('PLANLI', 'AKTIF', 'ASKIDA', 'SONLANDI')", name="durum_gecerli"
        ),
        sa.CheckConstraint(
            "bitis_tarihi IS NULL OR bitis_tarihi >= baslangic_tarihi", name="tarih_araligi_gecerli"
        ),
        sa.CheckConstraint(
            "(durum = 'SONLANDI' AND bitis_tarihi IS NOT NULL) OR durum <> 'SONLANDI'",
            name="sonlanma_gecerli",
        ),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(["personel_id"], ["personel.id"], name="fk_istihdam_personel"),
        sa.ForeignKeyConstraint(["isveren_kurum_id"], ["kurum.id"], name="fk_istihdam_isveren"),
        sa.ForeignKeyConstraint(["kurum_birimi_id"], ["kurum_birimi.id"], name="fk_istihdam_birim"),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_istihdam_olusturan"
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"], ["kullanici.id"], name="fk_istihdam_guncelleyen"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_istihdam"),
        sa.UniqueConstraint(
            "isveren_kurum_id", "istihdam_referansi", name="uq_istihdam_kurum_referans"
        ),
        sa.UniqueConstraint("uuid", name="uq_istihdam_uuid"),
    )
    for ad, kolonlar in (
        ("ix_istihdam_personel_id", ["personel_id"]),
        ("ix_istihdam_isveren_kurum_id", ["isveren_kurum_id"]),
        ("ix_istihdam_kurum_birimi_id", ["kurum_birimi_id"]),
        ("ix_istihdam_olusturan", ["olusturan_kullanici_id"]),
        ("ix_istihdam_guncelleyen", ["guncelleyen_kullanici_id"]),
        (
            "ix_istihdam_personel_kurum_tarih",
            ["personel_id", "isveren_kurum_id", "baslangic_tarihi", "bitis_tarihi"],
        ),
    ):
        op.create_index(ad, "istihdam", kolonlar)

    op.create_table(
        "ucret_sozlesmesi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("istihdam_id", KIMLIK, nullable=False),
        sa.Column("kaynak_dosya_id", KIMLIK, nullable=True),
        sa.Column("yerine_gectigi_ucret_sozlesmesi_id", KIMLIK, nullable=True),
        sa.Column("revizyon_no", sa.Integer(), nullable=False),
        sa.Column("ucret_turu", sa.String(20), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("gecerlilik_baslangic_tarihi", sa.Date(), nullable=False),
        sa.Column("gecerlilik_bitis_tarihi", sa.Date(), nullable=True),
        sa.Column("brut_ucret_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("net_ucret_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("para_birimi", sa.String(3), nullable=False),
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
        sa.CheckConstraint("revizyon_no >= 1", name="revizyon_no_pozitif"),
        sa.CheckConstraint(
            "ucret_turu IN ('AYLIK', 'GUNLUK', 'SAATLIK')", name="ucret_turu_gecerli"
        ),
        sa.CheckConstraint("durum IN ('TASLAK', 'ONAYLANDI', 'IPTAL')", name="durum_gecerli"),
        sa.CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        sa.CheckConstraint(
            "(brut_ucret_tutari IS NOT NULL AND brut_ucret_tutari > 0) OR "
            "(net_ucret_tutari IS NOT NULL AND net_ucret_tutari > 0)",
            name="ucret_tutari_zorunlu",
        ),
        sa.CheckConstraint(
            "(brut_ucret_tutari IS NULL OR brut_ucret_tutari > 0) AND "
            "(net_ucret_tutari IS NULL OR net_ucret_tutari > 0)",
            name="ucret_tutarlari_pozitif",
        ),
        sa.CheckConstraint(
            "length(para_birimi) = 3 AND para_birimi = upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(["istihdam_id"], ["istihdam.id"], name="fk_ucret_istihdam"),
        sa.ForeignKeyConstraint(["kaynak_dosya_id"], ["kaynak_dosya.id"], name="fk_ucret_kaynak"),
        sa.ForeignKeyConstraint(
            ["yerine_gectigi_ucret_sozlesmesi_id"], ["ucret_sozlesmesi.id"], name="fk_ucret_onceki"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_ucret_olusturan"
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"], ["kullanici.id"], name="fk_ucret_guncelleyen"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ucret_sozlesmesi"),
        sa.UniqueConstraint("istihdam_id", "revizyon_no", name="uq_ucret_istihdam_revizyon"),
        sa.UniqueConstraint("yerine_gectigi_ucret_sozlesmesi_id", name="uq_ucret_onceki"),
        sa.UniqueConstraint("uuid", name="uq_ucret_sozlesmesi_uuid"),
    )
    for ad, kolonlar in (
        ("ix_ucret_sozlesmesi_istihdam_id", ["istihdam_id"]),
        ("ix_ucret_sozlesmesi_kaynak_dosya_id", ["kaynak_dosya_id"]),
        ("ix_ucret_sozlesmesi_olusturan", ["olusturan_kullanici_id"]),
        ("ix_ucret_sozlesmesi_guncelleyen", ["guncelleyen_kullanici_id"]),
        (
            "ix_ucret_sozlesmesi_gecerlilik",
            ["istihdam_id", "gecerlilik_baslangic_tarihi", "gecerlilik_bitis_tarihi"],
        ),
    ):
        op.create_index(ad, "ucret_sozlesmesi", kolonlar)

    op.create_table(
        "yan_hak_tanimi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("istihdam_id", KIMLIK, nullable=False),
        sa.Column("saglayici_kurum_id", KIMLIK, nullable=True),
        sa.Column("yan_hak_kodu", sa.String(80), nullable=False),
        sa.Column("yan_hak_turu", sa.String(20), nullable=False),
        sa.Column("saglama_bicimi", sa.String(20), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("gecerlilik_baslangic_tarihi", sa.Date(), nullable=False),
        sa.Column("gecerlilik_bitis_tarihi", sa.Date(), nullable=True),
        sa.Column("ad", sa.String(150), nullable=False),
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
            "yan_hak_turu IN ('YEMEK', 'YOL', 'INTERNET', 'SAGLIK', 'BIRIKIM', 'DIGER')",
            name="yan_hak_turu_gecerli",
        ),
        sa.CheckConstraint(
            "saglama_bicimi IN ('NAKIT', 'KART_CUZDAN', 'AYNI', 'SIGORTA', 'DIGER')",
            name="saglama_bicimi_gecerli",
        ),
        sa.CheckConstraint("durum IN ('PLANLI', 'AKTIF', 'SONLANDI')", name="durum_gecerli"),
        sa.CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name="tarih_araligi_gecerli",
        ),
        sa.CheckConstraint(
            "(durum = 'SONLANDI' AND gecerlilik_bitis_tarihi IS NOT NULL) OR durum <> 'SONLANDI'",
            name="sonlanma_gecerli",
        ),
        sa.CheckConstraint("trim(yan_hak_kodu) <> ''", name="yan_hak_kodu_bos_degil"),
        sa.CheckConstraint("yan_hak_kodu = upper(yan_hak_kodu)", name="yan_hak_kodu_buyuk"),
        sa.CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(["istihdam_id"], ["istihdam.id"], name="fk_yan_hak_istihdam"),
        sa.ForeignKeyConstraint(["saglayici_kurum_id"], ["kurum.id"], name="fk_yan_hak_saglayici"),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_yan_hak_olusturan"
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"], ["kullanici.id"], name="fk_yan_hak_guncelleyen"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_yan_hak_tanimi"),
        sa.UniqueConstraint(
            "istihdam_id",
            "yan_hak_kodu",
            "gecerlilik_baslangic_tarihi",
            name="uq_yan_hak_istihdam_kod_baslangic",
        ),
        sa.UniqueConstraint("uuid", name="uq_yan_hak_tanimi_uuid"),
    )
    for ad, kolonlar in (
        ("ix_yan_hak_tanimi_istihdam_id", ["istihdam_id"]),
        ("ix_yan_hak_tanimi_saglayici_kurum_id", ["saglayici_kurum_id"]),
        ("ix_yan_hak_tanimi_olusturan", ["olusturan_kullanici_id"]),
        ("ix_yan_hak_tanimi_guncelleyen", ["guncelleyen_kullanici_id"]),
        (
            "ix_yan_hak_tanimi_gecerlilik",
            [
                "istihdam_id",
                "yan_hak_kodu",
                "gecerlilik_baslangic_tarihi",
                "gecerlilik_bitis_tarihi",
            ],
        ),
    ):
        op.create_index(ad, "yan_hak_tanimi", kolonlar)

    _tetikleyicileri_olustur()


def downgrade() -> None:
    postgres = op.get_bind().dialect.name == "postgresql"
    op.drop_table("yan_hak_tanimi")
    if postgres:
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_yan_hak_cakisma_dogrula()")
    op.drop_table("ucret_sozlesmesi")
    if postgres:
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_ucret_sozlesmesi_dogrula()")
    op.drop_table("istihdam")
    if postgres:
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_istihdam_cakisma_dogrula()")
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_istihdam_birim_dogrula()")
    op.drop_table("personel")
