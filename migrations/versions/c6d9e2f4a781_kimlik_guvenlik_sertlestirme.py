"""Kimlik ve temporal yetki guvenlik sertlestirmesi.

Revision ID: c6d9e2f4a781
Revises: b560477d4835
Create Date: 2026-08-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c6d9e2f4a781"
down_revision: str | None = "b560477d4835"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _idp_tetikleyicilerini_yenile() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        op.execute(
            "CREATE TRIGGER trg_kullanici_kimlik_saglayici_uuid_degismez "
            "BEFORE UPDATE ON kullanici_kimlik_saglayici FOR EACH ROW "
            "EXECUTE FUNCTION akilli_kasa_uuid_degismez()"
        )
        op.execute(
            "CREATE TRIGGER trg_kullanici_kimlik_saglayici_insan_zorunlu "
            "BEFORE INSERT OR UPDATE ON kullanici_kimlik_saglayici FOR EACH ROW "
            "EXECUTE FUNCTION akilli_kasa_insan_kullanici_zorunlu()"
        )
        return
    op.execute(
        "CREATE TRIGGER trg_kullanici_kimlik_saglayici_uuid_degismez "
        "BEFORE UPDATE OF uuid ON kullanici_kimlik_saglayici FOR EACH ROW "
        "WHEN OLD.uuid <> NEW.uuid BEGIN "
        "SELECT RAISE(ABORT, 'uuid degistirilemez'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_kullanici_kimlik_saglayici_insan_zorunlu "
        "BEFORE INSERT ON kullanici_kimlik_saglayici FOR EACH ROW "
        "WHEN (SELECT kullanici_turu FROM kullanici WHERE id = NEW.kullanici_id) "
        "<> 'INSAN' BEGIN SELECT RAISE(ABORT, "
        "'teknik kullaniciya interaktif bag veya rol verilemez'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_kullanici_kimlik_saglayici_insan_zorunlu_guncelle "
        "BEFORE UPDATE OF kullanici_id ON kullanici_kimlik_saglayici FOR EACH ROW "
        "WHEN (SELECT kullanici_turu FROM kullanici WHERE id = NEW.kullanici_id) "
        "<> 'INSAN' BEGIN SELECT RAISE(ABORT, "
        "'teknik kullaniciya interaktif bag veya rol verilemez'); END"
    )


def _temporal_ve_katalog_tetikleyicileri_olustur() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION akilli_kasa_temporal_cakisma_yok()
            RETURNS trigger AS $$
            DECLARE cakisma_var boolean;
            BEGIN
                IF TG_TABLE_NAME = 'kullanici_rol' THEN
                    SELECT EXISTS (
                        SELECT 1 FROM kullanici_rol x
                        WHERE x.id <> COALESCE(NEW.id, -1)
                          AND x.kullanici_id = NEW.kullanici_id AND x.rol_id = NEW.rol_id
                          AND tstzrange(x.gecerlilik_baslangic_zamani,
                              x.gecerlilik_bitis_zamani, '[)') &&
                              tstzrange(NEW.gecerlilik_baslangic_zamani,
                              NEW.gecerlilik_bitis_zamani, '[)')
                    ) INTO cakisma_var;
                ELSE
                    SELECT EXISTS (
                        SELECT 1 FROM rol_yetki x
                        WHERE x.id <> COALESCE(NEW.id, -1)
                          AND x.rol_id = NEW.rol_id AND x.yetki_id = NEW.yetki_id
                          AND tstzrange(x.gecerlilik_baslangic_zamani,
                              x.gecerlilik_bitis_zamani, '[)') &&
                              tstzrange(NEW.gecerlilik_baslangic_zamani,
                              NEW.gecerlilik_bitis_zamani, '[)')
                    ) INTO cakisma_var;
                END IF;
                IF cakisma_var THEN RAISE EXCEPTION 'temporal aralik cakismasi'; END IF;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql
            """
        )
        for tablo in ("kullanici_rol", "rol_yetki"):
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_cakisma_yok BEFORE INSERT OR UPDATE ON {tablo} "
                "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_temporal_cakisma_yok()"
            )
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_silme_yasak BEFORE DELETE ON {tablo} "
                "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_append_only()"
            )
        for tablo in ("kullanici_kimlik_saglayici", "yetki"):
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_silme_yasak BEFORE DELETE ON {tablo} "
                "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_append_only()"
            )
        op.execute(
            "CREATE TRIGGER trg_yetki_kod_degismez BEFORE UPDATE OF kod, modul_kodu ON yetki "
            "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_append_only()"
        )
        return

    for tablo, esleme in (
        ("kullanici_rol", "x.kullanici_id = NEW.kullanici_id AND x.rol_id = NEW.rol_id"),
        ("rol_yetki", "x.rol_id = NEW.rol_id AND x.yetki_id = NEW.yetki_id"),
    ):
        for eylem in ("INSERT", "UPDATE"):
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_cakisma_yok_{eylem.lower()} BEFORE {eylem} "
                f"ON {tablo} FOR EACH ROW WHEN EXISTS (SELECT 1 FROM {tablo} x "
                f"WHERE x.id <> COALESCE(NEW.id, -1) AND {esleme} "
                "AND x.gecerlilik_baslangic_zamani < "
                "COALESCE(NEW.gecerlilik_bitis_zamani, '9999-12-31T23:59:59') "
                "AND NEW.gecerlilik_baslangic_zamani < "
                "COALESCE(x.gecerlilik_bitis_zamani, '9999-12-31T23:59:59')) "
                "BEGIN SELECT RAISE(ABORT, 'temporal aralik cakismasi'); END"
            )
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_silme_yasak BEFORE DELETE ON {tablo} "
            "FOR EACH ROW BEGIN SELECT RAISE(ABORT, 'tarihsel bag silinemez'); END"
        )
    for tablo in ("kullanici_kimlik_saglayici", "yetki"):
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_silme_yasak BEFORE DELETE ON {tablo} "
            "FOR EACH ROW BEGIN SELECT RAISE(ABORT, 'guvenlik katalogu silinemez'); END"
        )
    op.execute(
        "CREATE TRIGGER trg_yetki_kod_degismez BEFORE UPDATE OF kod, modul_kodu ON yetki "
        "FOR EACH ROW BEGIN SELECT RAISE(ABORT, 'yetki kodu degistirilemez'); END"
    )


def upgrade() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "sqlite":
        for ad in (
            "trg_kullanici_kimlik_saglayici_uuid_degismez",
            "trg_kullanici_kimlik_saglayici_insan_zorunlu",
            "trg_kullanici_kimlik_saglayici_insan_zorunlu_guncelle",
        ):
            op.execute(f"DROP TRIGGER IF EXISTS {ad}")
    with op.batch_alter_table("kullanici_kimlik_saglayici") as batch_op:
        batch_op.drop_constraint("uq_kullanici_kimlik_saglayici_issuer", type_="unique")
        batch_op.create_unique_constraint(
            "uq_kullanici_kimlik_saglayici_gecmisi",
            ["issuer", "subject", "baglanma_zamani"],
        )
    op.create_index(
        "uq_kullanici_kimlik_saglayici_etkin_subject",
        "kullanici_kimlik_saglayici",
        ["issuer", "subject"],
        unique=True,
        sqlite_where=sa.text("baglantiyi_kesme_zamani IS NULL"),
        postgresql_where=sa.text("baglantiyi_kesme_zamani IS NULL"),
    )
    if baglanti.dialect.name == "sqlite":
        _idp_tetikleyicilerini_yenile()
    _temporal_ve_katalog_tetikleyicileri_olustur()


def downgrade() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        for tablo in ("kullanici_rol", "rol_yetki"):
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_cakisma_yok ON {tablo}")
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_silme_yasak ON {tablo}")
        for tablo in ("kullanici_kimlik_saglayici", "yetki"):
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_silme_yasak ON {tablo}")
        op.execute("DROP TRIGGER IF EXISTS trg_yetki_kod_degismez ON yetki")
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_temporal_cakisma_yok()")
    else:
        for tablo in ("kullanici_rol", "rol_yetki"):
            for eylem in ("insert", "update"):
                op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_cakisma_yok_{eylem}")
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_silme_yasak")
        for tablo in ("kullanici_kimlik_saglayici", "yetki"):
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_silme_yasak")
        op.execute("DROP TRIGGER IF EXISTS trg_yetki_kod_degismez")

    op.drop_index(
        "uq_kullanici_kimlik_saglayici_etkin_subject",
        table_name="kullanici_kimlik_saglayici",
    )
    if baglanti.dialect.name == "sqlite":
        for ad in (
            "trg_kullanici_kimlik_saglayici_uuid_degismez",
            "trg_kullanici_kimlik_saglayici_insan_zorunlu",
            "trg_kullanici_kimlik_saglayici_insan_zorunlu_guncelle",
        ):
            op.execute(f"DROP TRIGGER IF EXISTS {ad}")
    with op.batch_alter_table("kullanici_kimlik_saglayici") as batch_op:
        batch_op.drop_constraint("uq_kullanici_kimlik_saglayici_gecmisi", type_="unique")
        batch_op.create_unique_constraint(
            "uq_kullanici_kimlik_saglayici_issuer", ["issuer", "subject"]
        )
    if baglanti.dialect.name == "sqlite":
        _idp_tetikleyicilerini_yenile()
