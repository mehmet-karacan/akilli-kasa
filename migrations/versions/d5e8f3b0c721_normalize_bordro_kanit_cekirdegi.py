"""Normalize bordro, kalem, yan hak ve ucret bildirimi kanit cekirdegi

Revision ID: d5e8f3b0c721
Revises: c4d7e2a9b610
Create Date: 2026-08-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d5e8f3b0c721"
down_revision: str | None = "c4d7e2a9b610"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KIMLIK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
TABLOLAR = (
    "bordro_kaydi",
    "bordro_kalemi",
    "bordro_yan_hak",
    "ucret_bildirimi_kaniti",
    "ucret_bildirimi_eslesmesi",
)
APPEND_ONLY_TABLOLAR = TABLOLAR[1:]


def _temel_tetikleyicileri_olustur() -> None:
    if op.get_bind().dialect.name == "postgresql":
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


def _iliski_tetikleyicileri_postgresql() -> None:
    op.execute(
        """
        CREATE FUNCTION akilli_kasa_bordro_kaydi_dogrula()
        RETURNS trigger AS $$
        BEGIN
            IF EXTRACT(DAY FROM NEW.donem_tarihi) <> 1 THEN
                RAISE EXCEPTION 'bordro donemi ayin ilk gunu olmalidir';
            END IF;
            IF NEW.onceki_bordro_kaydi_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM bordro_kaydi onceki
                WHERE onceki.id = NEW.onceki_bordro_kaydi_id
                  AND onceki.istihdam_id = NEW.istihdam_id
                  AND onceki.donem_tarihi = NEW.donem_tarihi
                  AND onceki.revizyon_no < NEW.revizyon_no
            ) THEN
                RAISE EXCEPTION 'onceki bordro ayni istihdam ve donemin dusuk revizyonu olmalidir';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_bordro_kaydi_dogrula "
        "BEFORE INSERT OR UPDATE ON bordro_kaydi FOR EACH ROW "
        "EXECUTE FUNCTION akilli_kasa_bordro_kaydi_dogrula()"
    )
    op.execute(
        """
        CREATE FUNCTION akilli_kasa_bordro_yan_hak_dogrula()
        RETURNS trigger AS $$
        BEGIN
            IF (SELECT istihdam_id FROM yan_hak_tanimi WHERE id = NEW.yan_hak_tanimi_id)
               <> (SELECT istihdam_id FROM bordro_kaydi WHERE id = NEW.bordro_kaydi_id) THEN
                RAISE EXCEPTION 'yan hak tanimi bordronun istihdamina ait olmalidir';
            END IF;
            IF NEW.bordro_kalemi_id IS NOT NULL AND
               (SELECT bordro_kaydi_id FROM bordro_kalemi WHERE id = NEW.bordro_kalemi_id)
                   <> NEW.bordro_kaydi_id THEN
                RAISE EXCEPTION 'yan hak kalemi ayni bordroya ait olmalidir';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_bordro_yan_hak_dogrula "
        "BEFORE INSERT ON bordro_yan_hak FOR EACH ROW "
        "EXECUTE FUNCTION akilli_kasa_bordro_yan_hak_dogrula()"
    )
    op.execute(
        """
        CREATE FUNCTION akilli_kasa_ucret_bildirimi_eslesmesi_dogrula()
        RETURNS trigger AS $$
        DECLARE
            bildirim_istihdam BIGINT;
            bildirim_tur VARCHAR(30);
        BEGIN
            SELECT istihdam_id, bildirim_turu
              INTO bildirim_istihdam, bildirim_tur
              FROM ucret_bildirimi_kaniti
             WHERE id = NEW.ucret_bildirimi_kaniti_id;
            IF NEW.ucret_sozlesmesi_id IS NOT NULL AND
               ((SELECT istihdam_id FROM ucret_sozlesmesi
                 WHERE id = NEW.ucret_sozlesmesi_id) <> bildirim_istihdam OR
                bildirim_tur NOT IN ('UCRET_ARTISI', 'DIGER')) THEN
                RAISE EXCEPTION 'ucret bildirimi sozlesme eslesmesi gecersiz';
            END IF;
            IF NEW.bordro_kalemi_id IS NOT NULL AND
               ((SELECT bk.istihdam_id FROM bordro_kalemi kalem
                 JOIN bordro_kaydi bk ON bk.id = kalem.bordro_kaydi_id
                 WHERE kalem.id = NEW.bordro_kalemi_id) <> bildirim_istihdam OR
                bildirim_tur NOT IN ('PRIM_OZEL_ODUL', 'DIGER')) THEN
                RAISE EXCEPTION 'ucret bildirimi bordro kalemi eslesmesi gecersiz';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_ucret_bildirimi_eslesmesi_dogrula "
        "BEFORE INSERT ON ucret_bildirimi_eslesmesi FOR EACH ROW "
        "EXECUTE FUNCTION akilli_kasa_ucret_bildirimi_eslesmesi_dogrula()"
    )


def _iliski_tetikleyicileri_sqlite() -> None:
    for eylem in ("INSERT", "UPDATE"):
        op.execute(
            f"CREATE TRIGGER trg_bordro_kaydi_dogrula_{eylem.lower()} "
            f"BEFORE {eylem} ON bordro_kaydi FOR EACH ROW WHEN "
            "strftime('%d', NEW.donem_tarihi) <> '01' OR "
            "(NEW.onceki_bordro_kaydi_id IS NOT NULL AND NOT EXISTS ("
            "SELECT 1 FROM bordro_kaydi onceki "
            "WHERE onceki.id = NEW.onceki_bordro_kaydi_id "
            "AND onceki.istihdam_id = NEW.istihdam_id "
            "AND onceki.donem_tarihi = NEW.donem_tarihi "
            "AND onceki.revizyon_no < NEW.revizyon_no)) BEGIN "
            "SELECT RAISE(ABORT, 'bordro donem veya revizyon zinciri gecersiz'); END"
        )
    op.execute(
        "CREATE TRIGGER trg_bordro_yan_hak_dogrula_insert "
        "BEFORE INSERT ON bordro_yan_hak FOR EACH ROW WHEN "
        "(SELECT istihdam_id FROM yan_hak_tanimi WHERE id = NEW.yan_hak_tanimi_id) "
        "<> (SELECT istihdam_id FROM bordro_kaydi WHERE id = NEW.bordro_kaydi_id) OR "
        "(NEW.bordro_kalemi_id IS NOT NULL AND "
        "(SELECT bordro_kaydi_id FROM bordro_kalemi WHERE id = NEW.bordro_kalemi_id) "
        "<> NEW.bordro_kaydi_id) BEGIN "
        "SELECT RAISE(ABORT, 'bordro yan hak iliskisi gecersiz'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_ucret_bildirimi_eslesmesi_dogrula_insert "
        "BEFORE INSERT ON ucret_bildirimi_eslesmesi FOR EACH ROW WHEN "
        "(NEW.ucret_sozlesmesi_id IS NOT NULL AND ("
        "(SELECT istihdam_id FROM ucret_sozlesmesi WHERE id = NEW.ucret_sozlesmesi_id) "
        "<> (SELECT istihdam_id FROM ucret_bildirimi_kaniti "
        "WHERE id = NEW.ucret_bildirimi_kaniti_id) OR "
        "(SELECT bildirim_turu FROM ucret_bildirimi_kaniti "
        "WHERE id = NEW.ucret_bildirimi_kaniti_id) NOT IN ('UCRET_ARTISI', 'DIGER'))) OR "
        "(NEW.bordro_kalemi_id IS NOT NULL AND ("
        "(SELECT bk.istihdam_id FROM bordro_kalemi kalem "
        "JOIN bordro_kaydi bk ON bk.id = kalem.bordro_kaydi_id "
        "WHERE kalem.id = NEW.bordro_kalemi_id) <> "
        "(SELECT istihdam_id FROM ucret_bildirimi_kaniti "
        "WHERE id = NEW.ucret_bildirimi_kaniti_id) OR "
        "(SELECT bildirim_turu FROM ucret_bildirimi_kaniti "
        "WHERE id = NEW.ucret_bildirimi_kaniti_id) "
        "NOT IN ('PRIM_OZEL_ODUL', 'DIGER'))) BEGIN "
        "SELECT RAISE(ABORT, 'ucret bildirimi eslesmesi gecersiz'); END"
    )


def _tetikleyicileri_olustur() -> None:
    _temel_tetikleyicileri_olustur()
    if op.get_bind().dialect.name == "postgresql":
        _iliski_tetikleyicileri_postgresql()
    else:
        _iliski_tetikleyicileri_sqlite()


def upgrade() -> None:
    op.create_table(
        "bordro_kaydi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("istihdam_id", KIMLIK, nullable=False),
        sa.Column("kaynak_dosya_id", KIMLIK, nullable=False),
        sa.Column("onceki_bordro_kaydi_id", KIMLIK, nullable=True),
        sa.Column("donem_tarihi", sa.Date(), nullable=False),
        sa.Column("revizyon_no", sa.Integer(), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("aylik_net_ucret_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("aylik_brut_ucret_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("kazanc_toplam_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("yasal_kesinti_toplam_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("ek_kesinti_toplam_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("toplam_odenen_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("para_birimi", sa.String(3), nullable=True),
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
        sa.CheckConstraint("durum IN ('TASLAK', 'ONAYLANDI', 'IPTAL')", name="durum_gecerli"),
        sa.CheckConstraint(
            "(aylik_net_ucret_tutari IS NULL OR aylik_net_ucret_tutari >= 0) AND "
            "(aylik_brut_ucret_tutari IS NULL OR aylik_brut_ucret_tutari >= 0) AND "
            "(kazanc_toplam_tutari IS NULL OR kazanc_toplam_tutari >= 0) AND "
            "(yasal_kesinti_toplam_tutari IS NULL OR "
            "yasal_kesinti_toplam_tutari >= 0) AND "
            "(ek_kesinti_toplam_tutari IS NULL OR ek_kesinti_toplam_tutari >= 0) AND "
            "(toplam_odenen_tutari IS NULL OR toplam_odenen_tutari >= 0)",
            name="tutarlar_negatif_degil",
        ),
        sa.CheckConstraint(
            "para_birimi IS NOT NULL OR (aylik_net_ucret_tutari IS NULL AND "
            "aylik_brut_ucret_tutari IS NULL AND kazanc_toplam_tutari IS NULL AND "
            "yasal_kesinti_toplam_tutari IS NULL AND "
            "ek_kesinti_toplam_tutari IS NULL AND toplam_odenen_tutari IS NULL)",
            name="tutar_para_birimi_gecerli",
        ),
        sa.CheckConstraint(
            "para_birimi IS NULL OR (length(para_birimi) = 3 AND para_birimi = upper(para_birimi))",
            name="para_birimi_gecerli",
        ),
        sa.CheckConstraint("versiyon_no >= 1", name="versiyon_no_pozitif"),
        sa.ForeignKeyConstraint(["istihdam_id"], ["istihdam.id"], name="fk_bordro_kaydi_istihdam"),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"], ["kaynak_dosya.id"], name="fk_bordro_kaydi_kaynak"
        ),
        sa.ForeignKeyConstraint(
            ["onceki_bordro_kaydi_id"], ["bordro_kaydi.id"], name="fk_bordro_kaydi_onceki"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_bordro_kaydi_olusturan"
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"], ["kullanici.id"], name="fk_bordro_kaydi_guncelleyen"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bordro_kaydi"),
        sa.UniqueConstraint(
            "istihdam_id",
            "donem_tarihi",
            "revizyon_no",
            name="uq_bordro_kaydi_istihdam_donem_revizyon",
        ),
        sa.UniqueConstraint("kaynak_dosya_id", name="uq_bordro_kaydi_kaynak"),
        sa.UniqueConstraint("onceki_bordro_kaydi_id", name="uq_bordro_kaydi_onceki"),
        sa.UniqueConstraint("uuid", name="uq_bordro_kaydi_uuid"),
    )
    op.create_index("ix_bordro_kaydi_istihdam_id", "bordro_kaydi", ["istihdam_id"])
    op.create_index(
        "ix_bordro_kaydi_istihdam_donem", "bordro_kaydi", ["istihdam_id", "donem_tarihi"]
    )
    op.create_index("ix_bordro_kaydi_durum", "bordro_kaydi", ["durum"])
    op.create_index("ix_bordro_kaydi_olusturan", "bordro_kaydi", ["olusturan_kullanici_id"])
    op.create_index("ix_bordro_kaydi_guncelleyen", "bordro_kaydi", ["guncelleyen_kullanici_id"])
    op.create_index(
        "uq_bordro_kaydi_onayli_donem",
        "bordro_kaydi",
        ["istihdam_id", "donem_tarihi"],
        unique=True,
        sqlite_where=sa.text("durum = 'ONAYLANDI'"),
        postgresql_where=sa.text("durum = 'ONAYLANDI'"),
    )

    op.create_table(
        "bordro_kalemi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("bordro_kaydi_id", KIMLIK, nullable=False),
        sa.Column("kaynak_kayit_id", KIMLIK, nullable=True),
        sa.Column("kalem_kodu", sa.String(100), nullable=False),
        sa.Column("kalem_turu", sa.String(20), nullable=False),
        sa.Column("deger_turu", sa.String(20), nullable=False),
        sa.Column("bordro_etkisi", sa.String(20), nullable=False),
        sa.Column("sira_no", sa.Integer(), nullable=False),
        sa.Column("tutar", sa.Numeric(18, 2), nullable=True),
        sa.Column("sayisal_deger", sa.Numeric(18, 4), nullable=True),
        sa.Column("metin_degeri", sa.Text(), nullable=True),
        sa.Column("para_birimi", sa.String(3), nullable=True),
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
        sa.CheckConstraint(
            "kalem_turu IN ('KAZANC', 'MATRAH', 'YASAL_KESINTI', 'EK_KESINTI', 'CALISMA', 'BILGI')",
            name="kalem_turu_gecerli",
        ),
        sa.CheckConstraint(
            "deger_turu IN ('TUTAR', 'GUN', 'ORAN', 'ADET', 'METIN')", name="deger_turu_gecerli"
        ),
        sa.CheckConstraint(
            "bordro_etkisi IN ('NET_ARTIRIR', 'NET_AZALTIR', 'BRUT_BILGI', 'BILGI')",
            name="bordro_etkisi_gecerli",
        ),
        sa.CheckConstraint("sira_no >= 1", name="sira_no_pozitif"),
        sa.CheckConstraint("trim(kalem_kodu) <> ''", name="kalem_kodu_bos_degil"),
        sa.CheckConstraint("kalem_kodu = upper(kalem_kodu)", name="kalem_kodu_buyuk"),
        sa.CheckConstraint("trim(ad) <> ''", name="ad_bos_degil"),
        sa.CheckConstraint(
            "(deger_turu = 'TUTAR' AND tutar IS NOT NULL AND tutar >= 0 AND "
            "sayisal_deger IS NULL AND metin_degeri IS NULL AND "
            "para_birimi IS NOT NULL) OR "
            "(deger_turu IN ('GUN', 'ORAN', 'ADET') AND tutar IS NULL AND "
            "sayisal_deger IS NOT NULL AND sayisal_deger >= 0 AND "
            "metin_degeri IS NULL AND para_birimi IS NULL) OR "
            "(deger_turu = 'METIN' AND tutar IS NULL AND sayisal_deger IS NULL AND "
            "metin_degeri IS NOT NULL AND trim(metin_degeri) <> '' AND "
            "para_birimi IS NULL)",
            name="deger_xor_gecerli",
        ),
        sa.CheckConstraint(
            "para_birimi IS NULL OR (length(para_birimi) = 3 AND para_birimi = upper(para_birimi))",
            name="para_birimi_gecerli",
        ),
        sa.CheckConstraint(
            "(bordro_etkisi <> 'NET_ARTIRIR' OR kalem_turu = 'KAZANC') AND "
            "(bordro_etkisi <> 'NET_AZALTIR' OR "
            "kalem_turu IN ('YASAL_KESINTI', 'EK_KESINTI'))",
            name="etki_kalem_turu_gecerli",
        ),
        sa.ForeignKeyConstraint(
            ["bordro_kaydi_id"], ["bordro_kaydi.id"], name="fk_bordro_kalemi_bordro"
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"], ["kaynak_kayit.id"], name="fk_bordro_kalemi_kaynak"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_bordro_kalemi_olusturan"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bordro_kalemi"),
        sa.UniqueConstraint("bordro_kaydi_id", "kalem_kodu", name="uq_bordro_kalem_kod"),
        sa.UniqueConstraint("bordro_kaydi_id", "sira_no", name="uq_bordro_kalem_sira"),
        sa.UniqueConstraint("uuid", name="uq_bordro_kalemi_uuid"),
    )
    op.create_index("ix_bordro_kalemi_bordro_kaydi_id", "bordro_kalemi", ["bordro_kaydi_id"])
    op.create_index("ix_bordro_kalemi_kaynak_kayit_id", "bordro_kalemi", ["kaynak_kayit_id"])
    op.create_index("ix_bordro_kalemi_kod_tur", "bordro_kalemi", ["kalem_kodu", "kalem_turu"])
    op.create_index("ix_bordro_kalemi_olusturan", "bordro_kalemi", ["olusturan_kullanici_id"])

    op.create_table(
        "bordro_yan_hak",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("bordro_kaydi_id", KIMLIK, nullable=False),
        sa.Column("yan_hak_tanimi_id", KIMLIK, nullable=False),
        sa.Column("bordro_kalemi_id", KIMLIK, nullable=True),
        sa.Column("tahakkuk_tutari", sa.Numeric(18, 2), nullable=False),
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
        sa.CheckConstraint("tahakkuk_tutari > 0", name="tahakkuk_tutari_pozitif"),
        sa.CheckConstraint(
            "length(para_birimi) = 3 AND para_birimi = upper(para_birimi)",
            name="para_birimi_gecerli",
        ),
        sa.ForeignKeyConstraint(
            ["bordro_kaydi_id"], ["bordro_kaydi.id"], name="fk_bordro_yan_hak_bordro"
        ),
        sa.ForeignKeyConstraint(
            ["yan_hak_tanimi_id"], ["yan_hak_tanimi.id"], name="fk_bordro_yan_hak_tanim"
        ),
        sa.ForeignKeyConstraint(
            ["bordro_kalemi_id"], ["bordro_kalemi.id"], name="fk_bordro_yan_hak_kalem"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_bordro_yan_hak_olusturan"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bordro_yan_hak"),
        sa.UniqueConstraint("bordro_kaydi_id", "yan_hak_tanimi_id", name="uq_bordro_yan_hak_tanim"),
        sa.UniqueConstraint("bordro_kalemi_id", name="uq_bordro_yan_hak_kalem"),
        sa.UniqueConstraint("uuid", name="uq_bordro_yan_hak_uuid"),
    )
    op.create_index("ix_bordro_yan_hak_bordro_kaydi_id", "bordro_yan_hak", ["bordro_kaydi_id"])
    op.create_index("ix_bordro_yan_hak_yan_hak_tanimi_id", "bordro_yan_hak", ["yan_hak_tanimi_id"])
    op.create_index("ix_bordro_yan_hak_olusturan", "bordro_yan_hak", ["olusturan_kullanici_id"])

    op.create_table(
        "ucret_bildirimi_kaniti",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("istihdam_id", KIMLIK, nullable=False),
        sa.Column("kaynak_dosya_id", KIMLIK, nullable=False),
        sa.Column("bildirim_turu", sa.String(30), nullable=False),
        sa.Column("belge_tarihi", sa.Date(), nullable=True),
        sa.Column("gecerlilik_tarihi", sa.Date(), nullable=True),
        sa.Column("oran", sa.Numeric(8, 4), nullable=True),
        sa.Column("net_tutari", sa.Numeric(18, 2), nullable=True),
        sa.Column("para_birimi", sa.String(3), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=False),
        sa.CheckConstraint(
            "bildirim_turu IN ('UCRET_ARTISI', 'PRIM_OZEL_ODUL', 'DIGER')",
            name="bildirim_turu_gecerli",
        ),
        sa.CheckConstraint("oran IS NULL OR (oran > 0 AND oran <= 100)", name="oran_gecerli"),
        sa.CheckConstraint("net_tutari IS NULL OR net_tutari > 0", name="net_tutari_pozitif"),
        sa.CheckConstraint("oran IS NOT NULL OR net_tutari IS NOT NULL", name="deger_zorunlu"),
        sa.CheckConstraint(
            "(net_tutari IS NULL AND para_birimi IS NULL) OR "
            "(net_tutari IS NOT NULL AND para_birimi IS NOT NULL AND "
            "length(para_birimi) = 3 AND para_birimi = upper(para_birimi))",
            name="tutar_para_birimi_gecerli",
        ),
        sa.ForeignKeyConstraint(
            ["istihdam_id"], ["istihdam.id"], name="fk_ucret_bildirimi_istihdam"
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"], ["kaynak_dosya.id"], name="fk_ucret_bildirimi_kaynak"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_ucret_bildirimi_olusturan"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ucret_bildirimi_kaniti"),
        sa.UniqueConstraint(
            "kaynak_dosya_id", "bildirim_turu", name="uq_ucret_bildirimi_kaynak_tur"
        ),
        sa.UniqueConstraint("uuid", name="uq_ucret_bildirimi_kaniti_uuid"),
    )
    op.create_index(
        "ix_ucret_bildirimi_kaniti_istihdam_id", "ucret_bildirimi_kaniti", ["istihdam_id"]
    )
    op.create_index(
        "ix_ucret_bildirimi_kaniti_kaynak_dosya_id", "ucret_bildirimi_kaniti", ["kaynak_dosya_id"]
    )
    op.create_index(
        "ix_ucret_bildirimi_kaniti_olusturan", "ucret_bildirimi_kaniti", ["olusturan_kullanici_id"]
    )

    op.create_table(
        "ucret_bildirimi_eslesmesi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("ucret_bildirimi_kaniti_id", KIMLIK, nullable=False),
        sa.Column("ucret_sozlesmesi_id", KIMLIK, nullable=True),
        sa.Column("bordro_kalemi_id", KIMLIK, nullable=True),
        sa.Column("karar_kullanici_id", KIMLIK, nullable=False),
        sa.Column("karar_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("eslesme_nedeni", sa.Text(), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=False),
        sa.CheckConstraint(
            "(ucret_sozlesmesi_id IS NOT NULL AND bordro_kalemi_id IS NULL) OR "
            "(ucret_sozlesmesi_id IS NULL AND bordro_kalemi_id IS NOT NULL)",
            name="hedef_xor_gecerli",
        ),
        sa.CheckConstraint("trim(eslesme_nedeni) <> ''", name="eslesme_nedeni_bos_degil"),
        sa.ForeignKeyConstraint(
            ["ucret_bildirimi_kaniti_id"],
            ["ucret_bildirimi_kaniti.id"],
            name="fk_ucret_eslesme_bildirim",
        ),
        sa.ForeignKeyConstraint(
            ["ucret_sozlesmesi_id"], ["ucret_sozlesmesi.id"], name="fk_ucret_eslesme_sozlesme"
        ),
        sa.ForeignKeyConstraint(
            ["bordro_kalemi_id"], ["bordro_kalemi.id"], name="fk_ucret_eslesme_kalem"
        ),
        sa.ForeignKeyConstraint(
            ["karar_kullanici_id"], ["kullanici.id"], name="fk_ucret_eslesme_karar"
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"], ["kullanici.id"], name="fk_ucret_eslesme_olusturan"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ucret_bildirimi_eslesmesi"),
        sa.UniqueConstraint("ucret_bildirimi_kaniti_id", name="uq_ucret_eslesme_bildirim"),
        sa.UniqueConstraint("ucret_sozlesmesi_id", name="uq_ucret_eslesme_sozlesme"),
        sa.UniqueConstraint("bordro_kalemi_id", name="uq_ucret_eslesme_kalem"),
        sa.UniqueConstraint("uuid", name="uq_ucret_bildirimi_eslesmesi_uuid"),
    )
    op.create_index(
        "ix_ucret_bildirimi_eslesmesi_karar_kullanici_id",
        "ucret_bildirimi_eslesmesi",
        ["karar_kullanici_id"],
    )
    op.create_index(
        "ix_ucret_bildirimi_eslesmesi_olusturan",
        "ucret_bildirimi_eslesmesi",
        ["olusturan_kullanici_id"],
    )
    _tetikleyicileri_olustur()


def downgrade() -> None:
    postgres = op.get_bind().dialect.name == "postgresql"
    op.drop_table("ucret_bildirimi_eslesmesi")
    if postgres:
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_ucret_bildirimi_eslesmesi_dogrula()")
    op.drop_table("ucret_bildirimi_kaniti")
    op.drop_table("bordro_yan_hak")
    if postgres:
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_bordro_yan_hak_dogrula()")
    op.drop_table("bordro_kalemi")
    op.drop_table("bordro_kaydi")
    if postgres:
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_bordro_kaydi_dogrula()")
