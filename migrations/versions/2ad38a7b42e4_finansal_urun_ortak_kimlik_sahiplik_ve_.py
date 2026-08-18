"""finansal urun ortak kimlik sahiplik ve referans

Revision ID: 2ad38a7b42e4
Revises: d5e8f3b0c721
Create Date: 2026-08-18 21:44:52.672062
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2ad38a7b42e4"
down_revision: str | None = "d5e8f3b0c721"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _tetikleyicileri_olustur() -> None:
    tablolar = ("finansal_urun", "finansal_urun_referansi", "finansal_urun_sahibi")
    if op.get_bind().dialect.name == "postgresql":
        for tablo in tablolar:
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_uuid_degismez BEFORE UPDATE ON {tablo} "
                "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_uuid_degismez()"
            )
        op.execute(
            "CREATE TRIGGER trg_finansal_urun_referansi_append_only "
            "BEFORE UPDATE OR DELETE ON finansal_urun_referansi FOR EACH ROW "
            "EXECUTE FUNCTION akilli_kasa_append_only()"
        )
        op.execute(
            """
            CREATE FUNCTION akilli_kasa_finansal_urun_kurum_dogrula()
            RETURNS trigger AS $$ BEGIN
              IF NEW.ust_finansal_urun_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM finansal_urun u WHERE u.id=NEW.ust_finansal_urun_id
                  AND u.kurum_id=NEW.kurum_id
              ) THEN RAISE EXCEPTION 'ust finansal urun ayni kuruma ait olmalidir'; END IF;
              IF NEW.kurum_birimi_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM kurum_birimi b WHERE b.id=NEW.kurum_birimi_id
                  AND b.kurum_id=NEW.kurum_id
              ) THEN RAISE EXCEPTION 'finansal urun birimi ayni kuruma ait olmalidir'; END IF;
              RETURN NEW;
            END; $$ LANGUAGE plpgsql
            """
        )
        op.execute(
            "CREATE TRIGGER trg_finansal_urun_kurum_dogrula BEFORE INSERT OR UPDATE "
            "ON finansal_urun FOR EACH ROW "
            "EXECUTE FUNCTION akilli_kasa_finansal_urun_kurum_dogrula()"
        )
        op.execute(
            """
            CREATE FUNCTION akilli_kasa_finansal_urun_sahiplik_dogrula()
            RETURNS trigger AS $$ BEGIN
              IF EXISTS (
                SELECT 1 FROM finansal_urun_sahibi s
                 WHERE s.finansal_urun_id=NEW.finansal_urun_id AND s.kisi_id=NEW.kisi_id
                   AND s.sahiplik_rolu=NEW.sahiplik_rolu
                   AND s.id<>COALESCE(NEW.id,-1)
                   AND COALESCE(s.gecerlilik_bitis_tarihi, DATE '9999-12-31') >=
                       COALESCE(NEW.gecerlilik_baslangic_tarihi, DATE '0001-01-01')
                   AND COALESCE(NEW.gecerlilik_bitis_tarihi, DATE '9999-12-31') >=
                       COALESCE(s.gecerlilik_baslangic_tarihi, DATE '0001-01-01')
              ) THEN RAISE EXCEPTION 'sahiplik donemleri cakismamali'; END IF;
              RETURN NEW;
            END; $$ LANGUAGE plpgsql
            """
        )
        op.execute(
            "CREATE TRIGGER trg_finansal_urun_sahiplik_dogrula BEFORE INSERT OR UPDATE "
            "ON finansal_urun_sahibi FOR EACH ROW "
            "EXECUTE FUNCTION akilli_kasa_finansal_urun_sahiplik_dogrula()"
        )
        return

    for tablo in tablolar:
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_uuid_degismez BEFORE UPDATE OF uuid ON {tablo} "
            "FOR EACH ROW WHEN OLD.uuid <> NEW.uuid BEGIN "
            "SELECT RAISE(ABORT, 'uuid degistirilemez'); END"
        )
    for eylem in ("UPDATE", "DELETE"):
        op.execute(
            f"CREATE TRIGGER trg_finansal_urun_referansi_append_only_{eylem.lower()} "
            f"BEFORE {eylem} ON finansal_urun_referansi FOR EACH ROW BEGIN "
            "SELECT RAISE(ABORT, 'append-only tablo degistirilemez'); END"
        )
    for eylem in ("INSERT", "UPDATE"):
        op.execute(
            f"CREATE TRIGGER trg_finansal_urun_kurum_{eylem.lower()} BEFORE {eylem} "
            "ON finansal_urun FOR EACH ROW WHEN "
            "(NEW.ust_finansal_urun_id IS NOT NULL AND NOT EXISTS ("
            "SELECT 1 FROM finansal_urun u WHERE u.id=NEW.ust_finansal_urun_id "
            "AND u.kurum_id=NEW.kurum_id)) OR "
            "(NEW.kurum_birimi_id IS NOT NULL AND NOT EXISTS ("
            "SELECT 1 FROM kurum_birimi b WHERE b.id=NEW.kurum_birimi_id "
            "AND b.kurum_id=NEW.kurum_id)) BEGIN "
            "SELECT RAISE(ABORT, 'finansal urun kurum iliskisi gecersiz'); END"
        )
        op.execute(
            f"CREATE TRIGGER trg_finansal_urun_sahiplik_{eylem.lower()} BEFORE {eylem} "
            "ON finansal_urun_sahibi FOR EACH ROW WHEN EXISTS ("
            "SELECT 1 FROM finansal_urun_sahibi s "
            "WHERE s.finansal_urun_id=NEW.finansal_urun_id AND s.kisi_id=NEW.kisi_id "
            "AND s.sahiplik_rolu=NEW.sahiplik_rolu AND s.id<>coalesce(NEW.id,-1) "
            "AND coalesce(s.gecerlilik_bitis_tarihi,'9999-12-31') >= "
            "coalesce(NEW.gecerlilik_baslangic_tarihi,'0001-01-01') "
            "AND coalesce(NEW.gecerlilik_bitis_tarihi,'9999-12-31') >= "
            "coalesce(s.gecerlilik_baslangic_tarihi,'0001-01-01')) BEGIN "
            "SELECT RAISE(ABORT, 'sahiplik donemleri cakismamali'); END"
        )


def upgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    op.create_table(
        "finansal_urun",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column("kurum_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column(
            "kurum_birimi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=True
        ),
        sa.Column(
            "ust_finansal_urun_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=True,
        ),
        sa.Column("urun_kodu", sa.String(length=80), nullable=False),
        sa.Column("urun_turu", sa.String(length=30), nullable=False),
        sa.Column("durum", sa.String(length=20), nullable=False),
        sa.Column("detay_durumu", sa.String(length=20), nullable=False),
        sa.Column("acilis_tarihi", sa.Date(), nullable=True),
        sa.Column("kapanis_tarihi", sa.Date(), nullable=True),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("ad", sa.String(length=150), nullable=False),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("guncellenme_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "guncelleyen_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=True,
        ),
        sa.Column("versiyon_no", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "detay_durumu = 'BEKLIYOR'", name=op.f("ck_finansal_urun_detay_durumu_gecerli")
        ),
        sa.CheckConstraint(
            "durum IN ('AKTIF', 'KAPALI', 'IPTAL')", name=op.f("ck_finansal_urun_durum_gecerli")
        ),
        sa.CheckConstraint("trim(ad) <> ''", name=op.f("ck_finansal_urun_ad_bos_degil")),
        sa.CheckConstraint(
            "trim(urun_kodu) <> ''", name=op.f("ck_finansal_urun_urun_kodu_bos_degil")
        ),
        sa.CheckConstraint(
            "urun_turu IN ('BANKA_HESABI', 'EK_HESAP', 'KART_HESABI', 'KREDI')",
            name=op.f("ck_finansal_urun_urun_turu_gecerli"),
        ),
        sa.CheckConstraint(
            "kapanis_tarihi IS NULL OR acilis_tarihi IS NULL OR kapanis_tarihi >= acilis_tarihi",
            name=op.f("ck_finansal_urun_tarih_araligi_gecerli"),
        ),
        sa.CheckConstraint(
            "length(para_birimi) = 3 AND para_birimi = upper(para_birimi)",
            name=op.f("ck_finansal_urun_para_birimi_gecerli"),
        ),
        sa.CheckConstraint(
            "urun_kodu = upper(urun_kodu)", name=op.f("ck_finansal_urun_urun_kodu_buyuk")
        ),
        sa.CheckConstraint("versiyon_no >= 1", name=op.f("ck_finansal_urun_versiyon_no_pozitif")),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_finansal_urun_guncelleyen_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["kurum_birimi_id"],
            ["kurum_birimi.id"],
            name=op.f("fk_finansal_urun_kurum_birimi_id_kurum_birimi"),
        ),
        sa.ForeignKeyConstraint(
            ["kurum_id"], ["kurum.id"], name=op.f("fk_finansal_urun_kurum_id_kurum")
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_finansal_urun_olusturan_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["ust_finansal_urun_id"],
            ["finansal_urun.id"],
            name=op.f("fk_finansal_urun_ust_finansal_urun_id_finansal_urun"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_finansal_urun")),
        sa.UniqueConstraint("urun_kodu", name=op.f("uq_finansal_urun_urun_kodu")),
        sa.UniqueConstraint("uuid", name=op.f("uq_finansal_urun_uuid")),
    )
    op.create_index(
        "ix_finansal_urun_guncelleyen", "finansal_urun", ["guncelleyen_kullanici_id"], unique=False
    )
    op.create_index(
        "ix_finansal_urun_kurum_birimi_id", "finansal_urun", ["kurum_birimi_id"], unique=False
    )
    op.create_index(op.f("ix_finansal_urun_kurum_id"), "finansal_urun", ["kurum_id"], unique=False)
    op.create_index(
        "ix_finansal_urun_kurum_tur_durum",
        "finansal_urun",
        ["kurum_id", "urun_turu", "durum"],
        unique=False,
    )
    op.create_index(
        "ix_finansal_urun_olusturan", "finansal_urun", ["olusturan_kullanici_id"], unique=False
    )
    op.create_index(
        "ix_finansal_urun_ust_id", "finansal_urun", ["ust_finansal_urun_id"], unique=False
    )
    op.create_table(
        "finansal_urun_referansi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "finansal_urun_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("referans_turu", sa.String(length=30), nullable=False),
        sa.Column("referans_sonu", sa.String(length=4), nullable=False),
        sa.Column("kaynak_sistemi", sa.String(length=50), nullable=False),
        sa.Column("gecerlilik_baslangic_tarihi", sa.Date(), nullable=True),
        sa.Column("gecerlilik_bitis_tarihi", sa.Date(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(referans_sonu) = 4 AND "
            "substr(referans_sonu, 1, 1) BETWEEN '0' AND '9' AND "
            "substr(referans_sonu, 2, 1) BETWEEN '0' AND '9' AND "
            "substr(referans_sonu, 3, 1) BETWEEN '0' AND '9' AND "
            "substr(referans_sonu, 4, 1) BETWEEN '0' AND '9'",
            name=op.f("ck_finansal_urun_referansi_referans_sonu_gecerli"),
        ),
        sa.CheckConstraint(
            "referans_turu IN ('HESAP_SONU', 'KART_SONU', 'KREDI_SONU', 'DIGER_MASKELI')",
            name=op.f("ck_finansal_urun_referansi_referans_turu_gecerli"),
        ),
        sa.CheckConstraint(
            "trim(kaynak_sistemi) <> ''",
            name=op.f("ck_finansal_urun_referansi_kaynak_sistemi_bos_degil"),
        ),
        sa.CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR "
            "gecerlilik_baslangic_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name=op.f("ck_finansal_urun_referansi_tarih_araligi_gecerli"),
        ),
        sa.ForeignKeyConstraint(
            ["finansal_urun_id"],
            ["finansal_urun.id"],
            name=op.f("fk_finansal_urun_referansi_finansal_urun_id_finansal_urun"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_finansal_urun_referansi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_finansal_urun_referansi")),
        sa.UniqueConstraint(
            "finansal_urun_id",
            "referans_turu",
            "referans_sonu",
            "kaynak_sistemi",
            name="uq_finansal_urun_referans_kaniti",
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_finansal_urun_referansi_uuid")),
    )
    op.create_index(
        op.f("ix_finansal_urun_referansi_finansal_urun_id"),
        "finansal_urun_referansi",
        ["finansal_urun_id"],
        unique=False,
    )
    op.create_index(
        "ix_finansal_urun_referansi_olusturan",
        "finansal_urun_referansi",
        ["olusturan_kullanici_id"],
        unique=False,
    )
    op.create_index(
        "ix_finansal_urun_referansi_son",
        "finansal_urun_referansi",
        ["referans_turu", "referans_sonu"],
        unique=False,
    )
    op.create_table(
        "finansal_urun_sahibi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "finansal_urun_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("kisi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("sahiplik_rolu", sa.String(length=20), nullable=False),
        sa.Column("gecerlilik_baslangic_tarihi", sa.Date(), nullable=True),
        sa.Column("gecerlilik_bitis_tarihi", sa.Date(), nullable=True),
        sa.Column("birincil_mi", sa.Boolean(), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("guncellenme_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "guncelleyen_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=True,
        ),
        sa.Column("versiyon_no", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "sahiplik_rolu IN ('SAHIP', 'ORTAK_SAHIP', 'HAMIL', 'YETKILI')",
            name=op.f("ck_finansal_urun_sahibi_sahiplik_rolu_gecerli"),
        ),
        sa.CheckConstraint(
            "gecerlilik_bitis_tarihi IS NULL OR "
            "gecerlilik_baslangic_tarihi IS NULL OR "
            "gecerlilik_bitis_tarihi >= gecerlilik_baslangic_tarihi",
            name=op.f("ck_finansal_urun_sahibi_tarih_araligi_gecerli"),
        ),
        sa.CheckConstraint(
            "versiyon_no >= 1", name=op.f("ck_finansal_urun_sahibi_versiyon_no_pozitif")
        ),
        sa.ForeignKeyConstraint(
            ["finansal_urun_id"],
            ["finansal_urun.id"],
            name=op.f("fk_finansal_urun_sahibi_finansal_urun_id_finansal_urun"),
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_finansal_urun_sahibi_guncelleyen_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["kisi_id"], ["kisi.id"], name=op.f("fk_finansal_urun_sahibi_kisi_id_kisi")
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_finansal_urun_sahibi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_finansal_urun_sahibi")),
        sa.UniqueConstraint("uuid", name=op.f("uq_finansal_urun_sahibi_uuid")),
    )
    op.create_index(
        op.f("ix_finansal_urun_sahibi_finansal_urun_id"),
        "finansal_urun_sahibi",
        ["finansal_urun_id"],
        unique=False,
    )
    op.create_index(
        "ix_finansal_urun_sahibi_guncelleyen",
        "finansal_urun_sahibi",
        ["guncelleyen_kullanici_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_finansal_urun_sahibi_kisi_id"), "finansal_urun_sahibi", ["kisi_id"], unique=False
    )
    op.create_index(
        "ix_finansal_urun_sahibi_olusturan",
        "finansal_urun_sahibi",
        ["olusturan_kullanici_id"],
        unique=False,
    )
    op.create_index(
        "uq_finansal_urun_birincil_sahip",
        "finansal_urun_sahibi",
        ["finansal_urun_id"],
        unique=True,
        sqlite_where=sa.text("birincil_mi IS true AND gecerlilik_bitis_tarihi IS NULL"),
        postgresql_where=sa.text("birincil_mi IS true AND gecerlilik_bitis_tarihi IS NULL"),
    )
    op.create_index(
        "uq_finansal_urun_sahibi_aktif",
        "finansal_urun_sahibi",
        ["finansal_urun_id", "kisi_id", "sahiplik_rolu"],
        unique=True,
        sqlite_where=sa.text("gecerlilik_bitis_tarihi IS NULL"),
        postgresql_where=sa.text("gecerlilik_bitis_tarihi IS NULL"),
    )
    _tetikleyicileri_olustur()
    # ### end Alembic commands ###


def downgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_finansal_urun_sahiplik_dogrula() CASCADE")
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_finansal_urun_kurum_dogrula() CASCADE")
    op.drop_index(
        "uq_finansal_urun_sahibi_aktif",
        table_name="finansal_urun_sahibi",
        sqlite_where=sa.text("gecerlilik_bitis_tarihi IS NULL"),
        postgresql_where=sa.text("gecerlilik_bitis_tarihi IS NULL"),
    )
    op.drop_index(
        "uq_finansal_urun_birincil_sahip",
        table_name="finansal_urun_sahibi",
        sqlite_where=sa.text("birincil_mi IS true AND gecerlilik_bitis_tarihi IS NULL"),
        postgresql_where=sa.text("birincil_mi IS true AND gecerlilik_bitis_tarihi IS NULL"),
    )
    op.drop_index("ix_finansal_urun_sahibi_olusturan", table_name="finansal_urun_sahibi")
    op.drop_index(op.f("ix_finansal_urun_sahibi_kisi_id"), table_name="finansal_urun_sahibi")
    op.drop_index("ix_finansal_urun_sahibi_guncelleyen", table_name="finansal_urun_sahibi")
    op.drop_index(
        op.f("ix_finansal_urun_sahibi_finansal_urun_id"), table_name="finansal_urun_sahibi"
    )
    op.drop_table("finansal_urun_sahibi")
    op.drop_index("ix_finansal_urun_referansi_son", table_name="finansal_urun_referansi")
    op.drop_index("ix_finansal_urun_referansi_olusturan", table_name="finansal_urun_referansi")
    op.drop_index(
        op.f("ix_finansal_urun_referansi_finansal_urun_id"), table_name="finansal_urun_referansi"
    )
    op.drop_table("finansal_urun_referansi")
    op.drop_index("ix_finansal_urun_ust_id", table_name="finansal_urun")
    op.drop_index("ix_finansal_urun_olusturan", table_name="finansal_urun")
    op.drop_index("ix_finansal_urun_kurum_tur_durum", table_name="finansal_urun")
    op.drop_index(op.f("ix_finansal_urun_kurum_id"), table_name="finansal_urun")
    op.drop_index("ix_finansal_urun_kurum_birimi_id", table_name="finansal_urun")
    op.drop_index("ix_finansal_urun_guncelleyen", table_name="finansal_urun")
    op.drop_table("finansal_urun")
    # ### end Alembic commands ###
