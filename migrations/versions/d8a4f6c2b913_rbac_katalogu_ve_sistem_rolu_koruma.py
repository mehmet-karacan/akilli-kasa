"""RBAC katalogu ve sistem rolu koruma.

Revision ID: d8a4f6c2b913
Revises: c6d9e2f4a781
Create Date: 2026-08-19
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "d8a4f6c2b913"
down_revision: str | None = "c6d9e2f4a781"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RBAC_NAMESPACE = uuid.UUID("64c91264-36b1-5aae-ad97-60392b1cae06")
BASLANGIC = datetime(2026, 1, 1, tzinfo=UTC)
ROL_YETKILERI = {
    "SISTEM_YONETICISI": "*",
    "FINANS_YONETICISI": {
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
    },
    "GORUNTULEYICI": {
        "HAREKET_GORUNTULE",
        "FINANSAL_URUN_GORUNTULE",
        "BORDRO_GORUNTULE",
        "RAPOR_GORUNTULE",
    },
}


def _seed_rbac() -> None:
    baglanti = op.get_bind()
    bootstrap_id = baglanti.execute(
        sa.text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
    ).scalar_one()
    roller = dict(baglanti.execute(sa.text("SELECT kod, id FROM rol")).tuples().all())
    yetkiler = dict(baglanti.execute(sa.text("SELECT kod, id FROM yetki")).tuples().all())
    tablo = sa.table(
        "rol_yetki",
        sa.column("rol_id", sa.BigInteger),
        sa.column("yetki_id", sa.BigInteger),
        sa.column("gecerlilik_baslangic_zamani", sa.DateTime(timezone=True)),
        sa.column("uuid", sa.Uuid),
        sa.column("olusturan_kullanici_id", sa.BigInteger),
    )
    for rol_kodu, izinler in ROL_YETKILERI.items():
        rol_yetkileri = set(yetkiler) if izinler == "*" else izinler
        for yetki_kodu in sorted(rol_yetkileri):
            baglanti.execute(
                tablo.insert().values(
                    rol_id=roller[rol_kodu],
                    yetki_id=yetkiler[yetki_kodu],
                    gecerlilik_baslangic_zamani=BASLANGIC,
                    uuid=uuid.uuid5(RBAC_NAMESPACE, f"{rol_kodu}:{yetki_kodu}"),
                    olusturan_kullanici_id=bootstrap_id,
                )
            )


def _sistem_rolu_tetikleyicisini_olustur() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION akilli_kasa_sistem_rolu_degismez()
            RETURNS trigger AS $$
            BEGIN
                IF OLD.sistem_rolu_mu THEN RAISE EXCEPTION 'sistem rolu degistirilemez'; END IF;
                RETURN OLD;
            END;
            $$ LANGUAGE plpgsql
            """
        )
        op.execute(
            "CREATE TRIGGER trg_rol_sistem_degismez BEFORE UPDATE OR DELETE ON rol "
            "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_sistem_rolu_degismez()"
        )
        return
    for eylem in ("UPDATE", "DELETE"):
        op.execute(
            f"CREATE TRIGGER trg_rol_sistem_degismez_{eylem.lower()} BEFORE {eylem} ON rol "
            "FOR EACH ROW WHEN OLD.sistem_rolu_mu = 1 BEGIN "
            "SELECT RAISE(ABORT, 'sistem rolu degistirilemez'); END"
        )


def upgrade() -> None:
    _seed_rbac()
    _sistem_rolu_tetikleyicisini_olustur()


def downgrade() -> None:
    baglanti = op.get_bind()
    if baglanti.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_rol_sistem_degismez ON rol")
        op.execute("DROP FUNCTION IF EXISTS akilli_kasa_sistem_rolu_degismez()")
        op.execute("DROP TRIGGER IF EXISTS trg_rol_yetki_silme_yasak ON rol_yetki")
    else:
        for eylem in ("update", "delete"):
            op.execute(f"DROP TRIGGER IF EXISTS trg_rol_sistem_degismez_{eylem}")
        op.execute("DROP TRIGGER IF EXISTS trg_rol_yetki_silme_yasak")

    # UUID listesi katalogdan deterministik yeniden uretilir; gercek kullanici bagi silinmez.
    rol_yetki = sa.table("rol_yetki", sa.column("uuid", sa.Uuid))
    tum_yetkiler = [satir[0] for satir in baglanti.execute(sa.text("SELECT kod FROM yetki"))]
    uuidler = []
    for rol, izinler in ROL_YETKILERI.items():
        secili = tum_yetkiler if izinler == "*" else sorted(izinler)
        uuidler.extend(uuid.uuid5(RBAC_NAMESPACE, f"{rol}:{yetki}") for yetki in secili)
    baglanti.execute(rol_yetki.delete().where(rol_yetki.c.uuid.in_(uuidler)))

    if baglanti.dialect.name == "postgresql":
        op.execute(
            "CREATE TRIGGER trg_rol_yetki_silme_yasak BEFORE DELETE ON rol_yetki "
            "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_append_only()"
        )
    else:
        op.execute(
            "CREATE TRIGGER trg_rol_yetki_silme_yasak BEFORE DELETE ON rol_yetki "
            "FOR EACH ROW BEGIN SELECT RAISE(ABORT, 'tarihsel bag silinemez'); END"
        )
