"""kaynak ekstre ve cok ayakli hareket cekirdegi

Revision ID: 5c7eb54a7b7c
Revises: c1a3b9963d25
Create Date: 2026-08-19 01:20:23.113113
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5c7eb54a7b7c"
down_revision: str | None = "c1a3b9963d25"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KAYNAK_DOSYA_NAMESPACE = uuid.UUID("7ee0f416-fb8d-4d0a-9cff-560908301ac4")
KAYNAK_ISLEME_NAMESPACE = uuid.UUID("be714f35-801c-48a7-8c9a-bfd4c28abc94")
KAYNAK_KAYIT_NAMESPACE = uuid.UUID("fd3b22ed-66d5-42ea-98d6-cc415120736e")
ISLEM_NAMESPACE = uuid.UUID("2ce04bde-b2ec-468f-847d-748d82c90bf3")
ISLEM_KAYNAGI_NAMESPACE = uuid.UUID("2f96bf3c-b5da-4244-bd02-52905150af4c")

UUID_TABLOLARI = (
    "kaynak_dosya",
    "kaynak_isleme",
    "kaynak_kayit",
    "islem",
    "islem_kaynagi",
    "belge_karantina_nedeni",
    "islem_ayagi",
    "islem_bileseni",
    "hesap_ekstresi",
    "hesap_ekstresi_satiri",
    "kart_ekstresi",
    "kart_ekstresi_satiri",
    "kart_taksit_plani",
    "kart_taksiti",
    "kart_taksit_yansimasi",
    "kart_hesabi_odemesi",
    "kart_ekstresi_odeme_dagitimi",
    "kredi_odeme_olayi",
    "kredi_odeme_dagitimi",
    "kredi_odeme_dagitimi_bileseni",
    "bordro_odeme_eslesmesi",
)

APPEND_ONLY_TABLOLARI = (
    "kaynak_kayit",
    "islem_ayagi",
    "islem_bileseni",
    "hesap_ekstresi",
    "hesap_ekstresi_satiri",
    "kart_ekstresi",
    "kart_ekstresi_satiri",
    "kart_taksit_plani",
    "kart_taksiti",
    "kart_taksit_yansimasi",
    "kart_hesabi_odemesi",
    "kart_ekstresi_odeme_dagitimi",
    "kredi_odeme_olayi",
    "kredi_odeme_dagitimi",
    "kredi_odeme_dagitimi_bileseni",
    "bordro_odeme_eslesmesi",
)


def _tetikleyicileri_olustur() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for tablo in UUID_TABLOLARI:
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_uuid_degismez BEFORE UPDATE ON {tablo} "
                "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_uuid_degismez()"
            )
        for tablo in APPEND_ONLY_TABLOLARI:
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_append_only BEFORE UPDATE OR DELETE ON {tablo} "
                "FOR EACH ROW EXECUTE FUNCTION akilli_kasa_append_only()"
            )
        return

    for tablo in UUID_TABLOLARI:
        op.execute(
            f"CREATE TRIGGER trg_{tablo}_uuid_degismez BEFORE UPDATE OF uuid ON {tablo} "
            "FOR EACH ROW WHEN OLD.uuid <> NEW.uuid BEGIN "
            "SELECT RAISE(ABORT, 'uuid degistirilemez'); END"
        )
    for tablo in APPEND_ONLY_TABLOLARI:
        for eylem in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER trg_{tablo}_append_only_{eylem.lower()} BEFORE {eylem} "
                f"ON {tablo} FOR EACH ROW BEGIN "
                "SELECT RAISE(ABORT, 'append-only tablo degistirilemez'); END"
            )


def _tetikleyicileri_sil() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for tablo in APPEND_ONLY_TABLOLARI:
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_append_only ON {tablo}")
        for tablo in UUID_TABLOLARI:
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_uuid_degismez ON {tablo}")
        return

    for tablo in APPEND_ONLY_TABLOLARI:
        for eylem in ("update", "delete"):
            op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_append_only_{eylem}")
    for tablo in UUID_TABLOLARI:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{tablo}_uuid_degismez")


def _islem_kaynagi_kimlik_uretimini_olustur() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("CREATE SEQUENCE islem_kaynagi_id_seq OWNED BY islem_kaynagi.id")
    op.execute(
        "ALTER TABLE islem_kaynagi ALTER COLUMN id SET DEFAULT nextval('islem_kaynagi_id_seq')"
    )
    op.execute(
        "SELECT setval('islem_kaynagi_id_seq', COALESCE(MAX(id), 1), "
        "MAX(id) IS NOT NULL) FROM islem_kaynagi"
    )


def _islem_kaynagi_kimlik_uretimini_sil() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("ALTER TABLE islem_kaynagi ALTER COLUMN id DROP DEFAULT")
    op.execute("DROP SEQUENCE IF EXISTS islem_kaynagi_id_seq")


def _legacy_kimliklerini_doldur() -> None:
    connection = op.get_bind()
    user_id = connection.execute(
        sa.text(
            "SELECT id FROM kullanici WHERE kullanici_adi IN "
            "('migration', 'system-bootstrap') ORDER BY CASE kullanici_adi "
            "WHEN 'migration' THEN 0 ELSE 1 END LIMIT 1"
        )
    ).scalar()
    files = connection.execute(
        sa.text(
            "SELECT id, sha256, parser_adi, parser_surumu, durum, "
            "olusturulma_zamani, islenme_zamani, hata_ozeti FROM kaynak_dosya ORDER BY id"
        )
    ).mappings()
    processing_ids: dict[int, int] = {}
    for row in files:
        file_uuid = str(uuid.uuid5(KAYNAK_DOSYA_NAMESPACE, f"sha256:{row['sha256']}"))
        connection.execute(
            sa.text("UPDATE kaynak_dosya SET uuid=:uuid WHERE id=:id"),
            {"uuid": file_uuid, "id": row["id"]},
        )
        processing_uuid = str(uuid.uuid5(KAYNAK_ISLEME_NAMESPACE, f"legacy-file:{file_uuid}:1"))
        processing_id = connection.execute(
            sa.text(
                "INSERT INTO kaynak_isleme (kaynak_dosya_id, onceki_isleme_id, "
                "isleyici_adi, isleyici_surumu, deneme_no, calistirici_turu, durum, "
                "baslama_zamani, bitis_zamani, hata_kodu, hata_ozeti, uuid, "
                "olusturulma_zamani, olusturan_kullanici_id) VALUES (:file_id, NULL, "
                ":parser, :version, 1, 'LEGACY_GECIS', :status, :started, :finished, "
                "NULL, :error, :uuid, :created, :user_id) RETURNING id"
            ),
            {
                "file_id": row["id"],
                "parser": row["parser_adi"] or "legacy-parser",
                "version": row["parser_surumu"] or "1",
                "status": "TAMAMLANDI"
                if row["durum"] in {"ISLENDI", "TAMAMLANDI"}
                else "KARANTINA",
                "started": row["olusturulma_zamani"],
                "finished": row["islenme_zamani"] or row["olusturulma_zamani"],
                "error": row["hata_ozeti"],
                "uuid": processing_uuid,
                "created": row["olusturulma_zamani"],
                "user_id": user_id,
            },
        ).scalar_one()
        processing_ids[int(row["id"])] = int(processing_id)

    records = connection.execute(
        sa.text("SELECT id, kaynak_dosya_id, sira_no FROM kaynak_kayit ORDER BY id")
    ).mappings()
    for row in records:
        record_uuid = str(
            uuid.uuid5(
                KAYNAK_KAYIT_NAMESPACE,
                f"legacy-file:{row['kaynak_dosya_id']}:row:{row['sira_no']}",
            )
        )
        connection.execute(
            sa.text(
                "UPDATE kaynak_kayit SET kaynak_isleme_id=:processing_id, uuid=:uuid WHERE id=:id"
            ),
            {
                "processing_id": processing_ids[int(row["kaynak_dosya_id"])],
                "uuid": record_uuid,
                "id": row["id"],
            },
        )

    transactions = connection.execute(sa.text("SELECT id FROM islem ORDER BY id")).scalars()
    for transaction_id in transactions:
        transaction_uuid = str(uuid.uuid5(ISLEM_NAMESPACE, f"legacy-islem:{transaction_id}"))
        connection.execute(
            sa.text(
                "UPDATE islem SET durum='ONAYLANDI', uuid=:uuid, versiyon_no=1, "
                "olusturan_kullanici_id=:user_id WHERE id=:id"
            ),
            {"uuid": transaction_uuid, "user_id": user_id, "id": transaction_id},
        )

    links = connection.execute(
        sa.text(
            "SELECT islem_id, kaynak_kayit_id, birincil_mi FROM islem_kaynagi "
            "ORDER BY islem_id, kaynak_kayit_id"
        )
    ).mappings()
    for sequence, row in enumerate(links, start=1):
        link_uuid = str(
            uuid.uuid5(
                ISLEM_KAYNAGI_NAMESPACE,
                f"legacy:{row['islem_id']}:{row['kaynak_kayit_id']}",
            )
        )
        connection.execute(
            sa.text(
                "UPDATE islem_kaynagi SET id=:new_id, eslesen_tutar="
                "(SELECT tutar FROM islem WHERE id=:islem_id), algoritma_surumu="
                "'legacy-v1', uuid=:uuid, olusturan_kullanici_id=:user_id "
                "WHERE islem_id=:islem_id AND kaynak_kayit_id=:record_id"
            ),
            {
                "new_id": sequence,
                "islem_id": row["islem_id"],
                "record_id": row["kaynak_kayit_id"],
                "uuid": link_uuid,
                "user_id": user_id,
            },
        )


def upgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    op.create_table(
        "kaynak_isleme",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("kaynak_dosya_id", sa.Integer(), nullable=False),
        sa.Column("onceki_isleme_id", sa.Integer(), nullable=True),
        sa.Column("isleyici_adi", sa.String(length=100), nullable=False),
        sa.Column("isleyici_surumu", sa.String(length=30), nullable=False),
        sa.Column("deneme_no", sa.Integer(), nullable=False),
        sa.Column("calistirici_turu", sa.String(length=30), nullable=False),
        sa.Column("durum", sa.String(length=20), nullable=False),
        sa.Column("baslama_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bitis_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hata_kodu", sa.String(length=50), nullable=True),
        sa.Column("hata_ozeti", sa.String(length=500), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column("olusturulma_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "durum IN ('BASLADI', 'TAMAMLANDI', 'BASARISIZ', 'KARANTINA')",
            name=op.f("ck_kaynak_isleme_durum_gecerli"),
        ),
        sa.CheckConstraint("deneme_no>0", name=op.f("ck_kaynak_isleme_deneme_no_pozitif")),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"],
            ["kaynak_dosya.id"],
            name=op.f("fk_kaynak_isleme_kaynak_dosya_id_kaynak_dosya"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kaynak_isleme_olusturan_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["onceki_isleme_id"],
            ["kaynak_isleme.id"],
            name=op.f("fk_kaynak_isleme_onceki_isleme_id_kaynak_isleme"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kaynak_isleme")),
        sa.UniqueConstraint(
            "kaynak_dosya_id",
            "isleyici_adi",
            "isleyici_surumu",
            "deneme_no",
            name="uq_kaynak_isleme_deneme",
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_kaynak_isleme_uuid")),
    )
    with op.batch_alter_table("kaynak_isleme", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_kaynak_isleme_kaynak_dosya_id"), ["kaynak_dosya_id"], unique=False
        )

    op.create_table(
        "belge_karantina_nedeni",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column("kaynak_dosya_id", sa.Integer(), nullable=False),
        sa.Column("kaynak_isleme_id", sa.Integer(), nullable=True),
        sa.Column("neden_kodu", sa.String(length=50), nullable=False),
        sa.Column("aciklama", sa.String(length=500), nullable=False),
        sa.Column("durum", sa.String(length=20), nullable=False),
        sa.Column("cozulme_zamani", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "cozen_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=True,
        ),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "durum IN ('ACIK', 'COZULDU', 'GECERSIZ')",
            name=op.f("ck_belge_karantina_nedeni_durum_gecerli"),
        ),
        sa.ForeignKeyConstraint(
            ["cozen_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_belge_karantina_nedeni_cozen_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"],
            ["kaynak_dosya.id"],
            name=op.f("fk_belge_karantina_nedeni_kaynak_dosya_id_kaynak_dosya"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_isleme_id"],
            ["kaynak_isleme.id"],
            name=op.f("fk_belge_karantina_nedeni_kaynak_isleme_id_kaynak_isleme"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_belge_karantina_nedeni_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_belge_karantina_nedeni")),
        sa.UniqueConstraint("kaynak_dosya_id", "neden_kodu", name="uq_karantina_nedeni"),
        sa.UniqueConstraint("uuid", name=op.f("uq_belge_karantina_nedeni_uuid")),
    )
    with op.batch_alter_table("belge_karantina_nedeni", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_belge_karantina_nedeni_kaynak_dosya_id"),
            ["kaynak_dosya_id"],
            unique=False,
        )

    op.create_table(
        "islem_bileseni",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column("islem_id", sa.Integer(), nullable=False),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=True),
        sa.Column("bilesen_turu", sa.String(length=30), nullable=False),
        sa.Column("tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "bilesen_turu IN ('ANAPARA', 'FAIZ', 'KKDF', 'BSMV', 'VERGI', "
            "'KOMISYON', 'SIGORTA', 'GECIKME_FAIZI', 'DIGER')",
            name=op.f("ck_islem_bileseni_bilesen_turu_gecerli"),
        ),
        sa.CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name=op.f("ck_islem_bileseni_para_birimi_gecerli"),
        ),
        sa.CheckConstraint("tutar>=0", name=op.f("ck_islem_bileseni_tutar_negatif_degil")),
        sa.ForeignKeyConstraint(
            ["islem_id"],
            ["islem.id"],
            name=op.f("fk_islem_bileseni_islem_id_islem"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_islem_bileseni_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_islem_bileseni_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_islem_bileseni")),
        sa.UniqueConstraint("uuid", name=op.f("uq_islem_bileseni_uuid")),
    )
    with op.batch_alter_table("islem_bileseni", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_islem_bileseni_islem_id"), ["islem_id"], unique=False)
        batch_op.create_index("ix_islem_bileseni_kaynak", ["kaynak_kayit_id"], unique=False)
        batch_op.create_index("uq_islem_bileseni", ["islem_id", "bilesen_turu"], unique=True)

    op.create_table(
        "islem_ayagi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column("islem_id", sa.Integer(), nullable=False),
        sa.Column(
            "finansal_urun_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=True
        ),
        sa.Column(
            "kisi_borc_iliskisi_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=True,
        ),
        sa.Column("sira_no", sa.Integer(), nullable=False),
        sa.Column("ayak_turu", sa.String(length=20), nullable=False),
        sa.Column("yon", sa.String(length=10), nullable=False),
        sa.Column("tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("aciklama", sa.String(length=250), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "ayak_turu IN ('VARLIK', 'BORC', 'HARICI', 'GIDER_ETKISI', 'GELIR_ETKISI')",
            name=op.f("ck_islem_ayagi_ayak_turu_gecerli"),
        ),
        sa.CheckConstraint("yon IN ('ARTIS', 'AZALIS')", name=op.f("ck_islem_ayagi_yon_gecerli")),
        sa.CheckConstraint(
            "NOT (finansal_urun_id IS NOT NULL AND kisi_borc_iliskisi_id IS NOT NULL)",
            name=op.f("ck_islem_ayagi_tek_domain_bagi"),
        ),
        sa.CheckConstraint(
            "length(para_birimi)=3 AND para_birimi=upper(para_birimi)",
            name=op.f("ck_islem_ayagi_para_birimi_gecerli"),
        ),
        sa.CheckConstraint("tutar>0", name=op.f("ck_islem_ayagi_tutar_pozitif")),
        sa.ForeignKeyConstraint(
            ["finansal_urun_id"],
            ["finansal_urun.id"],
            name=op.f("fk_islem_ayagi_finansal_urun_id_finansal_urun"),
        ),
        sa.ForeignKeyConstraint(
            ["islem_id"],
            ["islem.id"],
            name=op.f("fk_islem_ayagi_islem_id_islem"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["kisi_borc_iliskisi_id"],
            ["kisi_borc_iliskisi.id"],
            name=op.f("fk_islem_ayagi_kisi_borc_iliskisi_id_kisi_borc_iliskisi"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_islem_ayagi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_islem_ayagi")),
        sa.UniqueConstraint("uuid", name=op.f("uq_islem_ayagi_uuid")),
    )
    with op.batch_alter_table("islem_ayagi", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_islem_ayagi_islem_id"), ["islem_id"], unique=False)
        batch_op.create_index("ix_islem_ayagi_kisi_borcu", ["kisi_borc_iliskisi_id"], unique=False)
        batch_op.create_index("ix_islem_ayagi_urun", ["finansal_urun_id"], unique=False)
        batch_op.create_index("uq_islem_ayagi_sira", ["islem_id", "sira_no"], unique=True)

    op.create_table(
        "bordro_odeme_eslesmesi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "bordro_kaydi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("islem_id", sa.Integer(), nullable=False),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=True),
        sa.Column("eslesen_tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("mutabakat_durumu", sa.String(length=20), nullable=False),
        sa.Column("eslesme_nedeni", sa.String(length=250), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name=op.f("ck_bordro_odeme_eslesmesi_mutabakat_durumu_gecerli"),
        ),
        sa.CheckConstraint(
            "eslesen_tutar>0", name=op.f("ck_bordro_odeme_eslesmesi_eslesen_tutar_pozitif")
        ),
        sa.ForeignKeyConstraint(
            ["bordro_kaydi_id"],
            ["bordro_kaydi.id"],
            name=op.f("fk_bordro_odeme_eslesmesi_bordro_kaydi_id_bordro_kaydi"),
        ),
        sa.ForeignKeyConstraint(
            ["islem_id"], ["islem.id"], name=op.f("fk_bordro_odeme_eslesmesi_islem_id_islem")
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_bordro_odeme_eslesmesi_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_bordro_odeme_eslesmesi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bordro_odeme_eslesmesi")),
        sa.UniqueConstraint("bordro_kaydi_id", "islem_id", name="uq_bordro_odeme_eslesmesi"),
        sa.UniqueConstraint("uuid", name=op.f("uq_bordro_odeme_eslesmesi_uuid")),
    )
    with op.batch_alter_table("bordro_odeme_eslesmesi", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_bordro_odeme_eslesmesi_bordro_kaydi_id"),
            ["bordro_kaydi_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_bordro_odeme_eslesmesi_islem_id"), ["islem_id"], unique=False
        )

    op.create_table(
        "hesap_ekstresi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "banka_hesabi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("kaynak_dosya_id", sa.Integer(), nullable=False),
        sa.Column(
            "yerine_gectigi_ekstre_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=True,
        ),
        sa.Column("donem_baslangic_tarihi", sa.Date(), nullable=False),
        sa.Column("donem_bitis_tarihi", sa.Date(), nullable=False),
        sa.Column("acilis_bakiyesi", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("kapanis_bakiyesi", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("revizyon_no", sa.Integer(), nullable=False),
        sa.Column("durum", sa.String(length=20), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "durum IN ('TASLAK', 'ONAYLANDI', 'YERINE_GECTI', 'IPTAL')",
            name=op.f("ck_hesap_ekstresi_durum_gecerli"),
        ),
        sa.CheckConstraint(
            "donem_bitis_tarihi>=donem_baslangic_tarihi",
            name=op.f("ck_hesap_ekstresi_donem_gecerli"),
        ),
        sa.CheckConstraint("revizyon_no>0", name=op.f("ck_hesap_ekstresi_revizyon_no_pozitif")),
        sa.ForeignKeyConstraint(
            ["banka_hesabi_id"],
            ["banka_hesabi.id"],
            name=op.f("fk_hesap_ekstresi_banka_hesabi_id_banka_hesabi"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"],
            ["kaynak_dosya.id"],
            name=op.f("fk_hesap_ekstresi_kaynak_dosya_id_kaynak_dosya"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_hesap_ekstresi_olusturan_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["yerine_gectigi_ekstre_id"],
            ["hesap_ekstresi.id"],
            name=op.f("fk_hesap_ekstresi_yerine_gectigi_ekstre_id_hesap_ekstresi"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_hesap_ekstresi")),
        sa.UniqueConstraint("kaynak_dosya_id", "revizyon_no", name="uq_hesap_ekstresi_kaynak"),
        sa.UniqueConstraint("uuid", name=op.f("uq_hesap_ekstresi_uuid")),
    )
    with op.batch_alter_table("hesap_ekstresi", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_hesap_ekstresi_banka_hesabi_id"), ["banka_hesabi_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_hesap_ekstresi_kaynak_dosya_id"), ["kaynak_dosya_id"], unique=False
        )

    op.create_table(
        "hesap_ekstresi_satiri",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "hesap_ekstresi_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=False),
        sa.Column("sira_no", sa.Integer(), nullable=False),
        sa.Column("islem_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valor_tarihi", sa.Date(), nullable=True),
        sa.Column("yon", sa.String(length=10), nullable=False),
        sa.Column("tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("bakiye", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("banka_islem_kodu", sa.String(length=50), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "yon IN ('BORC', 'ALACAK')", name=op.f("ck_hesap_ekstresi_satiri_yon_gecerli")
        ),
        sa.ForeignKeyConstraint(
            ["hesap_ekstresi_id"],
            ["hesap_ekstresi.id"],
            name=op.f("fk_hesap_ekstresi_satiri_hesap_ekstresi_id_hesap_ekstresi"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_hesap_ekstresi_satiri_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_hesap_ekstresi_satiri_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_hesap_ekstresi_satiri")),
        sa.UniqueConstraint("hesap_ekstresi_id", "kaynak_kayit_id", name="uq_hesap_satiri_kaynak"),
        sa.UniqueConstraint(
            "kaynak_kayit_id", name=op.f("uq_hesap_ekstresi_satiri_kaynak_kayit_id")
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_hesap_ekstresi_satiri_uuid")),
    )
    with op.batch_alter_table("hesap_ekstresi_satiri", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_hesap_ekstresi_satiri_hesap_ekstresi_id"),
            ["hesap_ekstresi_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_hesap_ekstresi_satiri_islem_zamani"), ["islem_zamani"], unique=False
        )

    op.create_table(
        "kart_ekstresi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kart_hesabi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("kaynak_dosya_id", sa.Integer(), nullable=False),
        sa.Column(
            "yerine_gectigi_ekstre_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=True,
        ),
        sa.Column("donem", sa.String(length=7), nullable=False),
        sa.Column("hesap_kesim_tarihi", sa.Date(), nullable=True),
        sa.Column("son_odeme_tarihi", sa.Date(), nullable=True),
        sa.Column("onceki_donem_borcu", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("harcama_toplami", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("iade_toplami", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("odeme_toplami", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("faiz_toplami", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("ucret_toplami", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("vergi_toplami", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("donem_borcu", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("asgari_odeme", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("revizyon_no", sa.Integer(), nullable=False),
        sa.Column("durum", sa.String(length=20), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "durum IN ('TASLAK', 'ONAYLANDI', 'YERINE_GECTI', 'IPTAL')",
            name=op.f("ck_kart_ekstresi_durum_gecerli"),
        ),
        sa.CheckConstraint("revizyon_no>0", name=op.f("ck_kart_ekstresi_revizyon_no_pozitif")),
        sa.ForeignKeyConstraint(
            ["kart_hesabi_id"],
            ["kart_hesabi.id"],
            name=op.f("fk_kart_ekstresi_kart_hesabi_id_kart_hesabi"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_dosya_id"],
            ["kaynak_dosya.id"],
            name=op.f("fk_kart_ekstresi_kaynak_dosya_id_kaynak_dosya"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kart_ekstresi_olusturan_kullanici_id_kullanici"),
        ),
        sa.ForeignKeyConstraint(
            ["yerine_gectigi_ekstre_id"],
            ["kart_ekstresi.id"],
            name=op.f("fk_kart_ekstresi_yerine_gectigi_ekstre_id_kart_ekstresi"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kart_ekstresi")),
        sa.UniqueConstraint("kaynak_dosya_id", "revizyon_no", name="uq_kart_ekstresi_kaynak"),
        sa.UniqueConstraint("uuid", name=op.f("uq_kart_ekstresi_uuid")),
    )
    with op.batch_alter_table("kart_ekstresi", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_kart_ekstresi_donem"), ["donem"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_kart_ekstresi_kart_hesabi_id"), ["kart_hesabi_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_kart_ekstresi_kaynak_dosya_id"), ["kaynak_dosya_id"], unique=False
        )

    op.create_table(
        "kart_hesabi_odemesi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kart_hesabi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("islem_id", sa.Integer(), nullable=False),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=True),
        sa.Column("odeme_tarihi", sa.Date(), nullable=False),
        sa.Column("odeme_tutari", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("mutabakat_durumu", sa.String(length=20), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name=op.f("ck_kart_hesabi_odemesi_mutabakat_durumu_gecerli"),
        ),
        sa.CheckConstraint(
            "odeme_tutari>0", name=op.f("ck_kart_hesabi_odemesi_odeme_tutari_pozitif")
        ),
        sa.ForeignKeyConstraint(
            ["islem_id"], ["islem.id"], name=op.f("fk_kart_hesabi_odemesi_islem_id_islem")
        ),
        sa.ForeignKeyConstraint(
            ["kart_hesabi_id"],
            ["kart_hesabi.id"],
            name=op.f("fk_kart_hesabi_odemesi_kart_hesabi_id_kart_hesabi"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_kart_hesabi_odemesi_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kart_hesabi_odemesi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kart_hesabi_odemesi")),
        sa.UniqueConstraint("islem_id", name=op.f("uq_kart_hesabi_odemesi_islem_id")),
        sa.UniqueConstraint("uuid", name=op.f("uq_kart_hesabi_odemesi_uuid")),
    )
    with op.batch_alter_table("kart_hesabi_odemesi", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_kart_hesabi_odemesi_kart_hesabi_id"), ["kart_hesabi_id"], unique=False
        )

    op.create_table(
        "kredi_odeme_olayi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kredi_sozlesmesi_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("islem_id", sa.Integer(), nullable=False),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=True),
        sa.Column("odeme_turu", sa.String(length=20), nullable=False),
        sa.Column("odeme_tarihi", sa.Date(), nullable=False),
        sa.Column("toplam_tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("mutabakat_durumu", sa.String(length=20), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name=op.f("ck_kredi_odeme_olayi_mutabakat_durumu_gecerli"),
        ),
        sa.CheckConstraint(
            "odeme_turu IN ('NORMAL', 'KISMI', 'EK_ODEME', 'GECIKMIS', "
            "'ERKEN_KAPAMA', 'NIHAI_KAPAMA', 'TERS_KAYIT')",
            name=op.f("ck_kredi_odeme_olayi_odeme_turu_gecerli"),
        ),
        sa.CheckConstraint(
            "toplam_tutar>0", name=op.f("ck_kredi_odeme_olayi_toplam_tutar_pozitif")
        ),
        sa.ForeignKeyConstraint(
            ["islem_id"], ["islem.id"], name=op.f("fk_kredi_odeme_olayi_islem_id_islem")
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_kredi_odeme_olayi_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["kredi_sozlesmesi_id"],
            ["kredi_sozlesmesi.id"],
            name=op.f("fk_kredi_odeme_olayi_kredi_sozlesmesi_id_kredi_sozlesmesi"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kredi_odeme_olayi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kredi_odeme_olayi")),
        sa.UniqueConstraint("islem_id", name=op.f("uq_kredi_odeme_olayi_islem_id")),
        sa.UniqueConstraint("uuid", name=op.f("uq_kredi_odeme_olayi_uuid")),
    )
    with op.batch_alter_table("kredi_odeme_olayi", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_kredi_odeme_olayi_kredi_sozlesmesi_id"),
            ["kredi_sozlesmesi_id"],
            unique=False,
        )

    op.create_table(
        "kart_ekstresi_odeme_dagitimi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kart_hesabi_odemesi_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column(
            "kart_ekstresi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("dagitilan_tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "dagitilan_tutar>0",
            name=op.f("ck_kart_ekstresi_odeme_dagitimi_dagitilan_tutar_pozitif"),
        ),
        sa.ForeignKeyConstraint(
            ["kart_ekstresi_id"],
            ["kart_ekstresi.id"],
            name=op.f("fk_kart_ekstresi_odeme_dagitimi_kart_ekstresi_id_kart_ekstresi"),
        ),
        sa.ForeignKeyConstraint(
            ["kart_hesabi_odemesi_id"],
            ["kart_hesabi_odemesi.id"],
            name=op.f("fk_kart_ekstresi_odeme_dagitimi_kart_hesabi_odemesi_id_kart_hesabi_odemesi"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kart_ekstresi_odeme_dagitimi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kart_ekstresi_odeme_dagitimi")),
        sa.UniqueConstraint(
            "kart_hesabi_odemesi_id", "kart_ekstresi_id", name="uq_kart_odeme_dagitim"
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_kart_ekstresi_odeme_dagitimi_uuid")),
    )
    op.create_table(
        "kart_ekstresi_satiri",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kart_ekstresi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=False),
        sa.Column("sira_no", sa.Integer(), nullable=False),
        sa.Column("islem_zamani", sa.DateTime(timezone=True), nullable=False),
        sa.Column("satir_turu", sa.String(length=20), nullable=False),
        sa.Column("tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("taksit_sirasi", sa.Integer(), nullable=True),
        sa.Column("toplam_taksit", sa.Integer(), nullable=True),
        sa.Column("aciklama", sa.Text(), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "satir_turu IN ('HARCAMA', 'IADE', 'IPTAL', 'ODEME', 'FAIZ', "
            "'UCRET', 'VERGI', 'NAKIT_AVANS', 'PUAN_BILGI')",
            name=op.f("ck_kart_ekstresi_satiri_satir_turu_gecerli"),
        ),
        sa.CheckConstraint("tutar>=0", name=op.f("ck_kart_ekstresi_satiri_tutar_negatif_degil")),
        sa.ForeignKeyConstraint(
            ["kart_ekstresi_id"],
            ["kart_ekstresi.id"],
            name=op.f("fk_kart_ekstresi_satiri_kart_ekstresi_id_kart_ekstresi"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_kart_ekstresi_satiri_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kart_ekstresi_satiri_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kart_ekstresi_satiri")),
        sa.UniqueConstraint("kart_ekstresi_id", "kaynak_kayit_id", name="uq_kart_satiri_kaynak"),
        sa.UniqueConstraint(
            "kaynak_kayit_id", name=op.f("uq_kart_ekstresi_satiri_kaynak_kayit_id")
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_kart_ekstresi_satiri_uuid")),
    )
    with op.batch_alter_table("kart_ekstresi_satiri", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_kart_ekstresi_satiri_islem_zamani"), ["islem_zamani"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_kart_ekstresi_satiri_kart_ekstresi_id"),
            ["kart_ekstresi_id"],
            unique=False,
        )

    op.create_table(
        "kart_taksit_plani",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kart_hesabi_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("kart_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=True),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=False),
        sa.Column("isyeri_id", sa.Integer(), nullable=True),
        sa.Column("islem_tarihi", sa.DateTime(timezone=True), nullable=False),
        sa.Column("orijinal_tutar", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("toplam_taksit", sa.Integer(), nullable=False),
        sa.Column("durum", sa.String(length=20), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "durum IN ('AKTIF', 'TAMAMLANDI', 'IPTAL')",
            name=op.f("ck_kart_taksit_plani_durum_gecerli"),
        ),
        sa.CheckConstraint(
            "orijinal_tutar IS NULL OR orijinal_tutar>0",
            name=op.f("ck_kart_taksit_plani_orijinal_tutar_pozitif"),
        ),
        sa.CheckConstraint(
            "toplam_taksit>1", name=op.f("ck_kart_taksit_plani_toplam_taksit_gecerli")
        ),
        sa.ForeignKeyConstraint(
            ["isyeri_id"], ["isyeri.id"], name=op.f("fk_kart_taksit_plani_isyeri_id_isyeri")
        ),
        sa.ForeignKeyConstraint(
            ["kart_hesabi_id"],
            ["kart_hesabi.id"],
            name=op.f("fk_kart_taksit_plani_kart_hesabi_id_kart_hesabi"),
        ),
        sa.ForeignKeyConstraint(
            ["kart_id"], ["kart.id"], name=op.f("fk_kart_taksit_plani_kart_id_kart")
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_kart_taksit_plani_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kart_taksit_plani_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kart_taksit_plani")),
        sa.UniqueConstraint("kaynak_kayit_id", name=op.f("uq_kart_taksit_plani_kaynak_kayit_id")),
        sa.UniqueConstraint("uuid", name=op.f("uq_kart_taksit_plani_uuid")),
    )
    with op.batch_alter_table("kart_taksit_plani", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_kart_taksit_plani_kart_hesabi_id"), ["kart_hesabi_id"], unique=False
        )

    op.create_table(
        "kart_taksiti",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kart_taksit_plani_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("sira_no", sa.Integer(), nullable=False),
        sa.Column("beklenen_donem", sa.String(length=7), nullable=False),
        sa.Column("vade_tarihi", sa.Date(), nullable=True),
        sa.Column("beklenen_tutar", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "beklenen_tutar IS NULL OR beklenen_tutar>0",
            name=op.f("ck_kart_taksiti_beklenen_tutar_pozitif"),
        ),
        sa.CheckConstraint("sira_no>0", name=op.f("ck_kart_taksiti_sira_no_pozitif")),
        sa.ForeignKeyConstraint(
            ["kart_taksit_plani_id"],
            ["kart_taksit_plani.id"],
            name=op.f("fk_kart_taksiti_kart_taksit_plani_id_kart_taksit_plani"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kart_taksiti_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kart_taksiti")),
        sa.UniqueConstraint("kart_taksit_plani_id", "sira_no", name="uq_kart_taksiti_sira"),
        sa.UniqueConstraint("uuid", name=op.f("uq_kart_taksiti_uuid")),
    )
    with op.batch_alter_table("kart_taksiti", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_kart_taksiti_kart_taksit_plani_id"),
            ["kart_taksit_plani_id"],
            unique=False,
        )

    op.create_table(
        "kredi_odeme_dagitimi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kredi_odeme_olayi_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column(
            "kredi_plan_taksiti_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=True),
        sa.Column("eslesen_tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("bag_turu", sa.String(length=30), nullable=False),
        sa.Column("mutabakat_durumu", sa.String(length=20), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name=op.f("ck_kredi_odeme_dagitimi_mutabakat_durumu_gecerli"),
        ),
        sa.CheckConstraint(
            "eslesen_tutar>0", name=op.f("ck_kredi_odeme_dagitimi_eslesen_tutar_pozitif")
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_kredi_odeme_dagitimi_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["kredi_odeme_olayi_id"],
            ["kredi_odeme_olayi.id"],
            name=op.f("fk_kredi_odeme_dagitimi_kredi_odeme_olayi_id_kredi_odeme_olayi"),
        ),
        sa.ForeignKeyConstraint(
            ["kredi_plan_taksiti_id"],
            ["kredi_plan_taksiti.id"],
            name=op.f("fk_kredi_odeme_dagitimi_kredi_plan_taksiti_id_kredi_plan_taksiti"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kredi_odeme_dagitimi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kredi_odeme_dagitimi")),
        sa.UniqueConstraint(
            "kredi_odeme_olayi_id", "kredi_plan_taksiti_id", name="uq_kredi_odeme_dagitim"
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_kredi_odeme_dagitimi_uuid")),
    )
    op.create_table(
        "kart_taksit_yansimasi",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kart_taksiti_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column(
            "kart_ekstresi_satiri_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("yansiyan_tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("mutabakat_durumu", sa.String(length=20), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mutabakat_durumu IN ('BEKLIYOR', 'ONAYLANDI', 'REDDEDILDI')",
            name=op.f("ck_kart_taksit_yansimasi_mutabakat_durumu_gecerli"),
        ),
        sa.CheckConstraint(
            "yansiyan_tutar>0", name=op.f("ck_kart_taksit_yansimasi_yansiyan_tutar_pozitif")
        ),
        sa.ForeignKeyConstraint(
            ["kart_ekstresi_satiri_id"],
            ["kart_ekstresi_satiri.id"],
            name=op.f("fk_kart_taksit_yansimasi_kart_ekstresi_satiri_id_kart_ekstresi_satiri"),
        ),
        sa.ForeignKeyConstraint(
            ["kart_taksiti_id"],
            ["kart_taksiti.id"],
            name=op.f("fk_kart_taksit_yansimasi_kart_taksiti_id_kart_taksiti"),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kart_taksit_yansimasi_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kart_taksit_yansimasi")),
        sa.UniqueConstraint(
            "kart_ekstresi_satiri_id", name=op.f("uq_kart_taksit_yansimasi_kart_ekstresi_satiri_id")
        ),
        sa.UniqueConstraint(
            "kart_taksiti_id", "kart_ekstresi_satiri_id", name="uq_taksit_yansimasi"
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_kart_taksit_yansimasi_uuid")),
    )
    with op.batch_alter_table("kart_taksit_yansimasi", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_kart_taksit_yansimasi_kart_taksiti_id"),
            ["kart_taksiti_id"],
            unique=False,
        )

    op.create_table(
        "kredi_odeme_dagitimi_bileseni",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column(
            "kredi_odeme_dagitimi_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("kaynak_kayit_id", sa.Integer(), nullable=True),
        sa.Column("bilesen_turu", sa.String(length=40), nullable=False),
        sa.Column("gerceklesen_tutar", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("para_birimi", sa.String(length=3), nullable=False),
        sa.Column("uuid", sa.Uuid(), nullable=False),
        sa.Column(
            "olusturulma_zamani",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "olusturan_kullanici_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "gerceklesen_tutar>=0",
            name=op.f("ck_kredi_odeme_dagitimi_bileseni_tutar_negatif_degil"),
        ),
        sa.ForeignKeyConstraint(
            ["kaynak_kayit_id"],
            ["kaynak_kayit.id"],
            name=op.f("fk_kredi_odeme_dagitimi_bileseni_kaynak_kayit_id_kaynak_kayit"),
        ),
        sa.ForeignKeyConstraint(
            ["kredi_odeme_dagitimi_id"],
            ["kredi_odeme_dagitimi.id"],
            name=op.f(
                "fk_kredi_odeme_dagitimi_bileseni_kredi_odeme_dagitimi_id_kredi_odeme_dagitimi"
            ),
        ),
        sa.ForeignKeyConstraint(
            ["olusturan_kullanici_id"],
            ["kullanici.id"],
            name=op.f("fk_kredi_odeme_dagitimi_bileseni_olusturan_kullanici_id_kullanici"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_kredi_odeme_dagitimi_bileseni")),
        sa.UniqueConstraint(
            "kredi_odeme_dagitimi_id", "bilesen_turu", name="uq_kredi_odeme_bilesen"
        ),
        sa.UniqueConstraint("uuid", name=op.f("uq_kredi_odeme_dagitimi_bileseni_uuid")),
    )
    with op.batch_alter_table("islem", schema=None) as batch_op:
        batch_op.add_column(sa.Column("durum", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("duzelttigi_islem_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("uuid", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "olusturan_kullanici_id",
                sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                nullable=True,
            )
        )
        batch_op.add_column(
            sa.Column(
                "guncelleyen_kullanici_id",
                sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                nullable=True,
            )
        )
        batch_op.add_column(sa.Column("versiyon_no", sa.Integer(), nullable=True))

    with op.batch_alter_table("islem_kaynagi", schema=None) as batch_op:
        batch_op.add_column(sa.Column("id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("eslesen_tutar", sa.Numeric(precision=18, scale=2), nullable=True)
        )
        batch_op.alter_column("birincil", new_column_name="birincil_mi")
        batch_op.add_column(sa.Column("algoritma_surumu", sa.String(length=30), nullable=True))
        batch_op.add_column(
            sa.Column(
                "karar_kullanici_id",
                sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                nullable=True,
            )
        )
        batch_op.add_column(sa.Column("uuid", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "olusturan_kullanici_id",
                sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                nullable=True,
            )
        )

    with op.batch_alter_table("kaynak_dosya", schema=None) as batch_op:
        batch_op.add_column(sa.Column("uuid", sa.Uuid(), nullable=True))

    with op.batch_alter_table("kaynak_kayit", schema=None) as batch_op:
        batch_op.add_column(sa.Column("kaynak_isleme_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("uuid", sa.Uuid(), nullable=True))

    _legacy_kimliklerini_doldur()

    with op.batch_alter_table("islem", schema=None) as batch_op:
        batch_op.alter_column("durum", nullable=False)
        batch_op.alter_column("uuid", nullable=False)
        batch_op.alter_column("versiyon_no", nullable=False)
        batch_op.create_unique_constraint(batch_op.f("uq_islem_uuid"), ["uuid"])
        batch_op.create_foreign_key(
            batch_op.f("fk_islem_olusturan_kullanici_id_kullanici"),
            "kullanici",
            ["olusturan_kullanici_id"],
            ["id"],
        )

        batch_op.create_foreign_key(
            batch_op.f("fk_islem_guncelleyen_kullanici_id_kullanici"),
            "kullanici",
            ["guncelleyen_kullanici_id"],
            ["id"],
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_islem_duzelttigi_islem_id_islem"),
            "islem",
            ["duzelttigi_islem_id"],
            ["id"],
        )

    with op.batch_alter_table("islem_kaynagi", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("pk_islem_kaynagi"), type_="primary")
        batch_op.drop_constraint(batch_op.f("uq_islem_kaynagi_kaynak_kayit_id"), type_="unique")
        batch_op.alter_column("id", nullable=False, autoincrement=True)
        batch_op.alter_column("uuid", nullable=False)
        batch_op.create_primary_key(batch_op.f("pk_islem_kaynagi"), ["id"])
        batch_op.create_unique_constraint("uq_islem_kaynagi_bag", ["islem_id", "kaynak_kayit_id"])
        batch_op.create_unique_constraint(batch_op.f("uq_islem_kaynagi_uuid"), ["uuid"])
        batch_op.create_foreign_key(
            batch_op.f("fk_islem_kaynagi_olusturan_kullanici_id_kullanici"),
            "kullanici",
            ["olusturan_kullanici_id"],
            ["id"],
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_islem_kaynagi_karar_kullanici_id_kullanici"),
            "kullanici",
            ["karar_kullanici_id"],
            ["id"],
        )
        batch_op.create_check_constraint(
            batch_op.f("ck_islem_kaynagi_guven_skoru_gecerli"),
            "guven_skoru IS NULL OR guven_skoru BETWEEN 0 AND 100",
        )
        batch_op.create_check_constraint(
            batch_op.f("ck_islem_kaynagi_tutar_negatif_degil"),
            "eslesen_tutar IS NULL OR eslesen_tutar>=0",
        )

    with op.batch_alter_table("kaynak_dosya", schema=None) as batch_op:
        batch_op.alter_column("uuid", nullable=False)
        batch_op.create_unique_constraint(batch_op.f("uq_kaynak_dosya_uuid"), ["uuid"])

    with op.batch_alter_table("kaynak_kayit", schema=None) as batch_op:
        batch_op.alter_column("kaynak_isleme_id", nullable=False)
        batch_op.alter_column("uuid", nullable=False)
        batch_op.create_unique_constraint(batch_op.f("uq_kaynak_kayit_uuid"), ["uuid"])
        batch_op.create_foreign_key(
            batch_op.f("fk_kaynak_kayit_kaynak_isleme_id_kaynak_isleme"),
            "kaynak_isleme",
            ["kaynak_isleme_id"],
            ["id"],
        )

    _islem_kaynagi_kimlik_uretimini_olustur()
    _tetikleyicileri_olustur()

    # ### end Alembic commands ###


def downgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    _tetikleyicileri_sil()
    _islem_kaynagi_kimlik_uretimini_sil()
    with op.batch_alter_table("kaynak_kayit", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_kaynak_kayit_kaynak_isleme_id_kaynak_isleme"), type_="foreignkey"
        )
        batch_op.drop_constraint(batch_op.f("uq_kaynak_kayit_uuid"), type_="unique")
        batch_op.drop_column("uuid")
        batch_op.drop_column("kaynak_isleme_id")

    with op.batch_alter_table("kaynak_dosya", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("uq_kaynak_dosya_uuid"), type_="unique")
        batch_op.drop_column("uuid")

    with op.batch_alter_table("islem_kaynagi", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("ck_islem_kaynagi_tutar_negatif_degil"), type_="check")
        batch_op.drop_constraint(batch_op.f("ck_islem_kaynagi_guven_skoru_gecerli"), type_="check")
        batch_op.drop_constraint(
            batch_op.f("fk_islem_kaynagi_karar_kullanici_id_kullanici"), type_="foreignkey"
        )
        batch_op.drop_constraint(
            batch_op.f("fk_islem_kaynagi_olusturan_kullanici_id_kullanici"), type_="foreignkey"
        )
        batch_op.drop_constraint(batch_op.f("pk_islem_kaynagi"), type_="primary")
        batch_op.drop_constraint(batch_op.f("uq_islem_kaynagi_uuid"), type_="unique")
        batch_op.drop_constraint("uq_islem_kaynagi_bag", type_="unique")
        batch_op.create_primary_key(batch_op.f("pk_islem_kaynagi"), ["islem_id", "kaynak_kayit_id"])
        batch_op.create_unique_constraint(
            batch_op.f("uq_islem_kaynagi_kaynak_kayit_id"), ["kaynak_kayit_id"]
        )
        batch_op.alter_column("birincil_mi", new_column_name="birincil")
        batch_op.drop_column("olusturan_kullanici_id")
        batch_op.drop_column("uuid")
        batch_op.drop_column("karar_kullanici_id")
        batch_op.drop_column("algoritma_surumu")
        batch_op.drop_column("eslesen_tutar")
        batch_op.drop_column("id")

    with op.batch_alter_table("islem", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_islem_duzelttigi_islem_id_islem"), type_="foreignkey"
        )
        batch_op.drop_constraint(
            batch_op.f("fk_islem_guncelleyen_kullanici_id_kullanici"), type_="foreignkey"
        )
        batch_op.drop_constraint(
            batch_op.f("fk_islem_olusturan_kullanici_id_kullanici"), type_="foreignkey"
        )
        batch_op.drop_constraint(batch_op.f("uq_islem_uuid"), type_="unique")
        batch_op.drop_column("versiyon_no")
        batch_op.drop_column("guncelleyen_kullanici_id")
        batch_op.drop_column("olusturan_kullanici_id")
        batch_op.drop_column("uuid")
        batch_op.drop_column("duzelttigi_islem_id")
        batch_op.drop_column("durum")

    op.drop_table("kredi_odeme_dagitimi_bileseni")
    with op.batch_alter_table("kart_taksit_yansimasi", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kart_taksit_yansimasi_kart_taksiti_id"))

    op.drop_table("kart_taksit_yansimasi")
    op.drop_table("kredi_odeme_dagitimi")
    with op.batch_alter_table("kart_taksiti", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kart_taksiti_kart_taksit_plani_id"))

    op.drop_table("kart_taksiti")
    with op.batch_alter_table("kart_taksit_plani", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kart_taksit_plani_kart_hesabi_id"))

    op.drop_table("kart_taksit_plani")
    with op.batch_alter_table("kart_ekstresi_satiri", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kart_ekstresi_satiri_kart_ekstresi_id"))
        batch_op.drop_index(batch_op.f("ix_kart_ekstresi_satiri_islem_zamani"))

    op.drop_table("kart_ekstresi_satiri")
    op.drop_table("kart_ekstresi_odeme_dagitimi")
    with op.batch_alter_table("kredi_odeme_olayi", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kredi_odeme_olayi_kredi_sozlesmesi_id"))

    op.drop_table("kredi_odeme_olayi")
    with op.batch_alter_table("kart_hesabi_odemesi", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kart_hesabi_odemesi_kart_hesabi_id"))

    op.drop_table("kart_hesabi_odemesi")
    with op.batch_alter_table("kart_ekstresi", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kart_ekstresi_kaynak_dosya_id"))
        batch_op.drop_index(batch_op.f("ix_kart_ekstresi_kart_hesabi_id"))
        batch_op.drop_index(batch_op.f("ix_kart_ekstresi_donem"))

    op.drop_table("kart_ekstresi")
    with op.batch_alter_table("hesap_ekstresi_satiri", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_hesap_ekstresi_satiri_islem_zamani"))
        batch_op.drop_index(batch_op.f("ix_hesap_ekstresi_satiri_hesap_ekstresi_id"))

    op.drop_table("hesap_ekstresi_satiri")
    with op.batch_alter_table("hesap_ekstresi", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_hesap_ekstresi_kaynak_dosya_id"))
        batch_op.drop_index(batch_op.f("ix_hesap_ekstresi_banka_hesabi_id"))

    op.drop_table("hesap_ekstresi")
    with op.batch_alter_table("bordro_odeme_eslesmesi", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_bordro_odeme_eslesmesi_islem_id"))
        batch_op.drop_index(batch_op.f("ix_bordro_odeme_eslesmesi_bordro_kaydi_id"))

    op.drop_table("bordro_odeme_eslesmesi")
    with op.batch_alter_table("islem_ayagi", schema=None) as batch_op:
        batch_op.drop_index("uq_islem_ayagi_sira")
        batch_op.drop_index("ix_islem_ayagi_urun")
        batch_op.drop_index("ix_islem_ayagi_kisi_borcu")
        batch_op.drop_index(batch_op.f("ix_islem_ayagi_islem_id"))

    op.drop_table("islem_ayagi")
    with op.batch_alter_table("islem_bileseni", schema=None) as batch_op:
        batch_op.drop_index("uq_islem_bileseni")
        batch_op.drop_index("ix_islem_bileseni_kaynak")
        batch_op.drop_index(batch_op.f("ix_islem_bileseni_islem_id"))

    op.drop_table("islem_bileseni")
    with op.batch_alter_table("belge_karantina_nedeni", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_belge_karantina_nedeni_kaynak_dosya_id"))

    op.drop_table("belge_karantina_nedeni")
    with op.batch_alter_table("kaynak_isleme", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_kaynak_isleme_kaynak_dosya_id"))

    op.drop_table("kaynak_isleme")
    # ### end Alembic commands ###
