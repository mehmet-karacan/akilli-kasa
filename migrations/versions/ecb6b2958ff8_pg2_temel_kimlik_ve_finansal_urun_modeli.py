"""D1 kimlik, temporal yetki ve denetim cekirdegi

Revision ID: ecb6b2958ff8
Revises: a12c45e78b90
Create Date: 2026-08-17
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "ecb6b2958ff8"
down_revision: str | None = "a12c45e78b90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KIMLIK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
BOOTSTRAP_UUID = uuid.UUID("00000000-0000-4000-8000-000000000001")
WORKER_UUID = uuid.UUID("00000000-0000-4000-8000-000000000002")
MIGRATION_UUID = uuid.UUID("00000000-0000-4000-8000-000000000003")
SEED_NAMESPACE = uuid.UUID("a489b0cc-f266-4f78-9073-97a2bd6d693e")
SEED_ZAMANI = datetime(2026, 1, 1, tzinfo=UTC)


def _uuid_tetikleyicileri_olustur(tablolar: tuple[str, ...]) -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION akilli_kasa_uuid_degismez()
            RETURNS trigger AS $$
            BEGIN
                IF NEW.uuid IS DISTINCT FROM OLD.uuid THEN
                    RAISE EXCEPTION 'uuid degistirilemez';
                END IF;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql
            """
        )
        for tablo in tablolar:
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_uuid_degismez "
                f"BEFORE UPDATE ON {tablo} FOR EACH ROW "
                "EXECUTE FUNCTION akilli_kasa_uuid_degismez()"
            )
        return

    for tablo in tablolar:
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_uuid_degismez "
            f"BEFORE UPDATE OF uuid ON {tablo} FOR EACH ROW "
            "WHEN OLD.uuid <> NEW.uuid BEGIN "
            "SELECT RAISE(ABORT, 'uuid degistirilemez'); END"
        )


def _guvenlik_tetikleyicileri_olustur() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION akilli_kasa_insan_kullanici_zorunlu()
            RETURNS trigger AS $$
            BEGIN
                IF (SELECT kullanici_turu FROM kullanici WHERE id = NEW.kullanici_id)
                   <> 'INSAN' THEN
                    RAISE EXCEPTION 'teknik kullaniciya interaktif bag veya rol verilemez';
                END IF;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql
            """
        )
        for tablo in ("kullanici_kimlik_saglayici", "kullanici_rol"):
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_insan_zorunlu "
                f"BEFORE INSERT OR UPDATE ON {tablo} FOR EACH ROW "
                "EXECUTE FUNCTION akilli_kasa_insan_kullanici_zorunlu()"
            )
        op.execute(
            """
            CREATE OR REPLACE FUNCTION akilli_kasa_append_only()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'append-only tablo degistirilemez';
            END;
            $$ LANGUAGE plpgsql
            """
        )
        op.execute(
            "CREATE TRIGGER trg_denetim_olayi_append_only "
            "BEFORE UPDATE OR DELETE ON denetim_olayi FOR EACH ROW "
            "EXECUTE FUNCTION akilli_kasa_append_only()"
        )
        return

    for tablo in ("kullanici_kimlik_saglayici", "kullanici_rol"):
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_insan_zorunlu "
            f"BEFORE INSERT ON {tablo} FOR EACH ROW "
            "WHEN (SELECT kullanici_turu FROM kullanici WHERE id = NEW.kullanici_id) "
            "<> 'INSAN' BEGIN SELECT RAISE(ABORT, "
            "'teknik kullaniciya interaktif bag veya rol verilemez'); END"
        )
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_insan_zorunlu_guncelle "
            f"BEFORE UPDATE OF kullanici_id ON {tablo} FOR EACH ROW "
            "WHEN (SELECT kullanici_turu FROM kullanici WHERE id = NEW.kullanici_id) "
            "<> 'INSAN' BEGIN SELECT RAISE(ABORT, "
            "'teknik kullaniciya interaktif bag veya rol verilemez'); END"
        )
    for eylem in ("UPDATE", "DELETE"):
        op.execute(
            f"CREATE TRIGGER trg_denetim_olayi_append_only_{eylem.lower()} "
            f"BEFORE {eylem} ON denetim_olayi FOR EACH ROW BEGIN "
            "SELECT RAISE(ABORT, 'append-only tablo degistirilemez'); END"
        )


def _seed_kimlik_katalogu() -> None:
    baglanti = op.get_bind()
    kullanici = sa.table(
        "kullanici",
        sa.column("kisi_id", KIMLIK),
        sa.column("kullanici_adi", sa.String),
        sa.column("gorunen_ad", sa.String),
        sa.column("kullanici_turu", sa.String),
        sa.column("durum", sa.String),
        sa.column("uuid", sa.Uuid),
        sa.column("olusturan_kullanici_id", KIMLIK),
        sa.column("versiyon_no", sa.Integer),
    )
    teknikler = (
        ("system-bootstrap", "System Bootstrap", BOOTSTRAP_UUID),
        ("worker-document", "Document Worker", WORKER_UUID),
        ("migration", "Migration", MIGRATION_UUID),
    )
    for kullanici_adi, gorunen_ad, kimlik in teknikler:
        baglanti.execute(
            kullanici.insert().values(
                kisi_id=None,
                kullanici_adi=kullanici_adi,
                gorunen_ad=gorunen_ad,
                kullanici_turu="SISTEM",
                durum="AKTIF",
                uuid=kimlik,
                olusturan_kullanici_id=None,
                versiyon_no=1,
            )
        )
    bootstrap_id = baglanti.execute(
        sa.select(kullanici.c.olusturan_kullanici_id).where(kullanici.c.uuid == BOOTSTRAP_UUID)
    ).scalar_one_or_none()
    if bootstrap_id is not None:
        raise RuntimeError("Bootstrap seed temiz tabloda baslamali")
    bootstrap_satiri_id = baglanti.execute(
        sa.text("SELECT id FROM kullanici WHERE uuid = :uuid"),
        {"uuid": BOOTSTRAP_UUID.hex if baglanti.dialect.name == "sqlite" else BOOTSTRAP_UUID},
    ).scalar_one()
    baglanti.execute(
        kullanici.update()
        .where(kullanici.c.olusturan_kullanici_id.is_(None))
        .values(olusturan_kullanici_id=bootstrap_satiri_id)
    )

    rol = sa.table(
        "rol",
        sa.column("kod", sa.String),
        sa.column("ad", sa.String),
        sa.column("sistem_rolu_mu", sa.Boolean),
        sa.column("durum", sa.String),
        sa.column("uuid", sa.Uuid),
        sa.column("olusturan_kullanici_id", KIMLIK),
        sa.column("versiyon_no", sa.Integer),
    )
    for kod, ad in (
        ("SISTEM_YONETICISI", "Sistem Yoneticisi"),
        ("FINANS_YONETICISI", "Finans Yoneticisi"),
        ("GORUNTULEYICI", "Goruntuleyici"),
    ):
        baglanti.execute(
            rol.insert().values(
                kod=kod,
                ad=ad,
                sistem_rolu_mu=True,
                durum="AKTIF",
                uuid=uuid.uuid5(SEED_NAMESPACE, f"rol:{kod}"),
                olusturan_kullanici_id=bootstrap_satiri_id,
                versiyon_no=1,
            )
        )

    yetki = sa.table(
        "yetki",
        sa.column("kod", sa.String),
        sa.column("modul_kodu", sa.String),
        sa.column("ad", sa.String),
        sa.column("uuid", sa.Uuid),
        sa.column("olusturan_kullanici_id", KIMLIK),
    )
    yetkiler = (
        "KULLANICI_GORUNTULE",
        "KULLANICI_YONET",
        "ROL_GORUNTULE",
        "ROL_YONET",
        "BELGE_YUKLE",
        "BELGE_ISLE",
        "BELGE_ONAYLA",
        "HAREKET_GORUNTULE",
        "HAREKET_SINIFLANDIR",
        "HAREKET_ONAYLA",
        "FINANSAL_URUN_GORUNTULE",
        "FINANSAL_URUN_YONET",
        "BORDRO_GORUNTULE",
        "BORDRO_YONET",
        "RAPOR_GORUNTULE",
    )
    for kod in yetkiler:
        modul = kod.split("_", 1)[0]
        baglanti.execute(
            yetki.insert().values(
                kod=kod,
                modul_kodu=modul,
                ad=kod.replace("_", " ").title(),
                uuid=uuid.uuid5(SEED_NAMESPACE, f"yetki:{kod}"),
                olusturan_kullanici_id=bootstrap_satiri_id,
            )
        )


def upgrade() -> None:
    op.create_table(
        "kisi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("ad", sa.String(100), nullable=False),
        sa.Column("ikinci_ad", sa.String(100), nullable=True),
        sa.Column("soyad", sa.String(100), nullable=False),
        sa.Column("tercih_edilen_ad", sa.String(100), nullable=True),
        sa.Column("dogum_tarihi", sa.Date(), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=True),
        sa.Column("guncellenme_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("guncelleyen_kullanici_id", KIMLIK, nullable=True),
        sa.Column("versiyon_no", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint("versiyon_no >= 1", name=op.f("ck_kisi_versiyon_no_pozitif")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kisi")),
        sa.UniqueConstraint("uuid", name=op.f("uq_kisi_uuid")),
    )
    op.create_table(
        "kullanici",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kisi_id", KIMLIK, nullable=True),
        sa.Column("kullanici_adi", sa.String(100), nullable=False),
        sa.Column("gorunen_ad", sa.String(150), nullable=False),
        sa.Column("e_posta", sa.String(320), nullable=True),
        sa.Column("telefon", sa.String(30), nullable=True),
        sa.Column("kullanici_turu", sa.String(20), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False),
        sa.Column("son_giris_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("kapatilma_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("kapatilma_nedeni", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=True),
        sa.Column("guncellenme_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("guncelleyen_kullanici_id", KIMLIK, nullable=True),
        sa.Column("versiyon_no", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "kullanici_turu IN ('INSAN', 'SISTEM')", name=op.f("ck_kullanici_tur_gecerli")
        ),
        sa.CheckConstraint(
            "durum IN ('DAVETLI', 'AKTIF', 'ASKIDA', 'KAPALI')",
            name=op.f("ck_kullanici_durum_gecerli"),
        ),
        sa.CheckConstraint(
            "(kullanici_turu = 'SISTEM' AND kisi_id IS NULL) OR "
            "(kullanici_turu = 'INSAN' AND kisi_id IS NOT NULL)",
            name=op.f("ck_kullanici_kisi_bagi_gecerli"),
        ),
        sa.CheckConstraint(
            "(durum = 'KAPALI' AND kapatilma_zamani IS NOT NULL) OR durum <> 'KAPALI'",
            name=op.f("ck_kullanici_kapanis_gecerli"),
        ),
        sa.CheckConstraint("versiyon_no >= 1", name=op.f("ck_kullanici_versiyon_no_pozitif")),
        sa.ForeignKeyConstraint(["kisi_id"], ["kisi.id"], name=op.f("fk_kullanici_kisi_id_kisi")),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name="fk_kullanici_olusturan_kullanici_id_kullanici",
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name="fk_kullanici_guncelleyen_kullanici_id_kullanici",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kullanici")),
        sa.UniqueConstraint("uuid", name=op.f("uq_kullanici_uuid")),
    )
    op.create_index(
        "uq_kullanici_kullanici_adi_lower",
        "kullanici",
        [sa.text("lower(kullanici_adi)")],
        unique=True,
    )
    op.create_index(op.f("ix_kullanici_kisi_id"), "kullanici", ["kisi_id"])
    with op.batch_alter_table("kisi") as batch_op:
        batch_op.create_foreign_key(
            "fk_kisi_olusturan_kullanici_id_kullanici",
            "kullanici",
            ["olusturan_kullanici_id"],
            ["id"],
        )
        batch_op.create_foreign_key(
            "fk_kisi_guncelleyen_kullanici_id_kullanici",
            "kullanici",
            ["guncelleyen_kullanici_id"],
            ["id"],
        )

    _seed_kimlik_katalogu_baslangici_icin_tablolar()
    _seed_kimlik_katalogu()
    with op.batch_alter_table("kullanici") as batch_op:
        batch_op.alter_column("olusturan_kullanici_id", existing_type=KIMLIK, nullable=False)
    with op.batch_alter_table("kisi") as batch_op:
        batch_op.alter_column("olusturan_kullanici_id", existing_type=KIMLIK, nullable=False)

    _uuid_tetikleyicileri_olustur(
        (
            "kisi",
            "kullanici",
            "kullanici_kimlik_saglayici",
            "rol",
            "yetki",
            "rol_yetki",
            "kullanici_rol",
            "denetim_olayi",
        )
    )
    _guvenlik_tetikleyicileri_olustur()


def _seed_kimlik_katalogu_baslangici_icin_tablolar() -> None:
    op.create_table(
        "kullanici_kimlik_saglayici",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kullanici_id", KIMLIK, nullable=False),
        sa.Column("issuer", sa.String(500), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("audience", sa.String(255), nullable=False),
        sa.Column("e_posta", sa.String(320), nullable=True),
        sa.Column("baglanma_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("baglantiyi_kesme_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("son_dogrulama_zamani", sa.DateTime(timezone=True), nullable=True),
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
        sa.Column("versiyon_no", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "baglantiyi_kesme_zamani IS NULL OR baglantiyi_kesme_zamani >= baglanma_zamani",
            name=op.f("ck_kullanici_kimlik_saglayici_tarih_araligi_gecerli"),
        ),
        sa.CheckConstraint(
            "versiyon_no >= 1", name=op.f("ck_kullanici_kimlik_saglayici_versiyon_no_pozitif")
        ),
        sa.ForeignKeyConstraint(
            ["kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kullanici_kimlik_saglayici_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kullanici_kimlik_saglayici_olusturan_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kullanici_kimlik_saglayici_guncelleyen_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kullanici_kimlik_saglayici")),
        sa.UniqueConstraint("issuer", "subject", name=op.f("uq_kullanici_kimlik_saglayici_issuer")),
        sa.UniqueConstraint("uuid", name=op.f("uq_kullanici_kimlik_saglayici_uuid")),
    )
    op.create_index(
        op.f("ix_kullanici_kimlik_saglayici_kullanici_id"),
        "kullanici_kimlik_saglayici",
        ["kullanici_id"],
    )
    op.create_table(
        "rol",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kod", sa.String(80), nullable=False),
        sa.Column("ad", sa.String(150), nullable=False),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("sistem_rolu_mu", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False),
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
        sa.Column("versiyon_no", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint("durum IN ('AKTIF', 'KAPALI')", name=op.f("ck_rol_durum_gecerli")),
        sa.CheckConstraint("versiyon_no >= 1", name=op.f("ck_rol_versiyon_no_pozitif")),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_rol_olusturan_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_rol_guncelleyen_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rol")),
        sa.UniqueConstraint("kod", name=op.f("uq_rol_kod")),
        sa.UniqueConstraint("uuid", name=op.f("uq_rol_uuid")),
    )
    op.create_table(
        "yetki",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kod", sa.String(100), nullable=False),
        sa.Column("modul_kodu", sa.String(80), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_yetki_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_yetki")),
        sa.UniqueConstraint("kod", name=op.f("uq_yetki_kod")),
        sa.UniqueConstraint("uuid", name=op.f("uq_yetki_uuid")),
    )
    op.create_index(op.f("ix_yetki_modul_kodu"), "yetki", ["modul_kodu"])
    op.create_table(
        "rol_yetki",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("rol_id", KIMLIK, nullable=False),
        sa.Column("yetki_id", KIMLIK, nullable=False),
        sa.Column("gecerlilik_baslangic_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("gecerlilik_bitis_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("olusturan_kullanici_id", KIMLIK, nullable=False),
        sa.CheckConstraint(
            "gecerlilik_bitis_zamani IS NULL OR "
            "gecerlilik_bitis_zamani > gecerlilik_baslangic_zamani",
            name=op.f("ck_rol_yetki_tarih_araligi_gecerli"),
        ),
        sa.ForeignKeyConstraint(["rol_id"], ["rol.id"], name=op.f("fk_rol_yetki_rol_id_rol")),
        sa.ForeignKeyConstraint(
            ["yetki_id"], ["yetki.id"], name=op.f("fk_rol_yetki_yetki_id_yetki")
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_rol_yetki_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rol_yetki")),
        sa.UniqueConstraint(
            "rol_id", "yetki_id", "gecerlilik_baslangic_zamani", name=op.f("uq_rol_yetki_rol_id")
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_rol_yetki_uuid")),
    )
    op.create_index(op.f("ix_rol_yetki_rol_id"), "rol_yetki", ["rol_id"])
    op.create_index(op.f("ix_rol_yetki_yetki_id"), "rol_yetki", ["yetki_id"])
    op.create_table(
        "kullanici_rol",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("kullanici_id", KIMLIK, nullable=False),
        sa.Column("rol_id", KIMLIK, nullable=False),
        sa.Column("gecerlilik_baslangic_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("gecerlilik_bitis_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("atanma_nedeni", sa.Text(), nullable=True),
        sa.Column("sona_erme_nedeni", sa.Text(), nullable=True),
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
        sa.Column("versiyon_no", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "gecerlilik_bitis_zamani IS NULL OR "
            "gecerlilik_bitis_zamani > gecerlilik_baslangic_zamani",
            name=op.f("ck_kullanici_rol_tarih_araligi_gecerli"),
        ),
        sa.CheckConstraint("versiyon_no >= 1", name=op.f("ck_kullanici_rol_versiyon_no_pozitif")),
        sa.ForeignKeyConstraint(
            ["kullanici_id"], ["kullanici.id"], name=op.f("fk_kullanici_rol_kullanici_id_kullanici")
        ),
        sa.ForeignKeyConstraint(["rol_id"], ["rol.id"], name=op.f("fk_kullanici_rol_rol_id_rol")),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kullanici_rol_olusturan_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["guncelleyen_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kullanici_rol_guncelleyen_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kullanici_rol")),
        sa.UniqueConstraint(
            "kullanici_id",
            "rol_id",
            "gecerlilik_baslangic_zamani",
            name=op.f("uq_kullanici_rol_kullanici_id"),
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_kullanici_rol_uuid")),
    )
    op.create_index(op.f("ix_kullanici_rol_kullanici_id"), "kullanici_rol", ["kullanici_id"])
    op.create_index(op.f("ix_kullanici_rol_rol_id"), "kullanici_rol", ["rol_id"])
    op.create_table(
        "denetim_olayi",
        sa.Column("id", KIMLIK, sa.Identity(), nullable=False),
        sa.Column("yuruten_kullanici_id", KIMLIK, nullable=False),
        sa.Column("tetikleyen_kullanici_id", KIMLIK, nullable=True),
        sa.Column("kaynak_dosya_id", sa.Integer(), nullable=True),
        sa.Column("hedef_turu", sa.String(80), nullable=False),
        sa.Column("hedef_uuid", sa.Uuid(), nullable=False),
        sa.Column("olay_turu", sa.String(80), nullable=False),
        sa.Column("islem_kaynagi", sa.String(20), nullable=False),
        sa.Column(
            "olay_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("correlation_uuid", sa.Uuid(), nullable=True),
        sa.Column("onceki_ozet", sa.JSON(), nullable=True),
        sa.Column("sonraki_ozet", sa.JSON(), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "islem_kaynagi IN ('KULLANICI', 'SISTEM', 'WORKER', 'MIGRASYON')",
            name=op.f("ck_denetim_olayi_islem_kaynagi_gecerli"),
        ),
        sa.ForeignKeyConstraint(
            ["yuruten_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_denetim_olayi_yuruten_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["tetikleyen_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_denetim_olayi_tetikleyen_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"],
            ["kaynak_dosya.id"],
            name=op.f("fk_denetim_olayi_kaynak_dosya_id_kaynak_dosya"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_denetim_olayi")),
        sa.UniqueConstraint("uuid", name=op.f("uq_denetim_olayi_uuid")),
    )
    op.create_index(
        op.f("ix_denetim_olayi_yuruten_kullanici_id"), "denetim_olayi", ["yuruten_kullanici_id"]
    )
    op.create_index(op.f("ix_denetim_olayi_hedef_uuid"), "denetim_olayi", ["hedef_uuid"])
    op.create_index(op.f("ix_denetim_olayi_olay_zamani"), "denetim_olayi", ["olay_zamani"])


def _tetikleyicileri_kaldir() -> None:
    baglanti = op.get_bind()
    tablolar = (
        "kisi",
        "kullanici",
        "kullanici_kimlik_saglayici",
        "rol",
        "yetki",
        "rol_yetki",
        "kullanici_rol",
        "denetim_olayi",
    )
    if baglanti.dialect.name == "postgresql":
        for tablo in tablolar:
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_uuid_degismez ON {tablo}")
        for tablo in ("kullanici_kimlik_saglayici", "kullanici_rol"):
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_insan_zorunlu ON {tablo}")
        op.execute("DROP TRIGGER IF EXISTS trg_denetim_olayi_append_only ON denetim_olayi")
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_uuid_degismez()")
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_insan_kullanici_zorunlu()")
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_append_only()")
        return
    for tablo in tablolar:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_uuid_degismez")
    for tablo in ("kullanici_kimlik_saglayici", "kullanici_rol"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_insan_zorunlu")
        op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_insan_zorunlu_guncelle")
    op.execute("DROP TRIGGER IF EXISTS trg_denetim_olayi_append_only_update")
    op.execute("DROP TRIGGER IF EXISTS trg_denetim_olayi_append_only_delete")


def downgrade() -> None:
    _tetikleyicileri_kaldir()
    op.drop_table("denetim_olayi")
    op.drop_table("kullanici_rol")
    op.drop_table("rol_yetki")
    op.drop_table("yetki")
    op.drop_table("rol")
    op.drop_table("kullanici_kimlik_saglayici")
    with op.batch_alter_table("kisi") as batch_op:
        batch_op.drop_constraint("fk_kisi_olusturan_kullanici_id_kullanici", type_="foreignkey")
        batch_op.drop_constraint("fk_kisi_guncelleyen_kullanici_id_kullanici", type_="foreignkey")
    with op.batch_alter_table("kullanici") as batch_op:
        batch_op.drop_constraint("fk_kullanici_kisi_id_kisi", type_="foreignkey")
        batch_op.drop_constraint(
            "fk_kullanici_olusturan_kullanici_id_kullanici", type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_kullanici_guncelleyen_kullanici_id_kullanici", type_="foreignkey"
        )
    op.drop_table("kullanici")
    op.drop_table("kisi")
