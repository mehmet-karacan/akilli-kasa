"""Plan kalemi normalize kategori bagi ve tasinabilir kimlik

Revision ID: e2f4a6b8c901
Revises: d8a4f6c2b913
Create Date: 2026-08-19 10:35:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e2f4a6b8c901"
down_revision: str | None = "d8a4f6c2b913"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PLAN_NAMESPACE = uuid.UUID("32f6a69a-c0b1-4f8e-9410-684f627d2378")


def upgrade() -> None:
    with op.batch_alter_table("plan_kalemi") as batch_op:
        batch_op.add_column(
            sa.Column(
                "kategori_tanimi_id",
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
        batch_op.add_column(sa.Column("guncellenme_zamani", sa.DateTime(timezone=True)))
        batch_op.add_column(
            sa.Column(
                "guncelleyen_kullanici_id",
                sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                nullable=True,
            )
        )
        batch_op.add_column(sa.Column("versiyon_no", sa.Integer(), nullable=True))

    connection = op.get_bind()
    creator_id = connection.execute(
        sa.text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
    ).scalar_one()
    plan_ids = connection.execute(sa.text("SELECT id FROM plan_kalemi ORDER BY id")).scalars()
    for plan_id in plan_ids:
        plan_uuid = uuid.uuid5(PLAN_NAMESPACE, f"legacy-plan:{plan_id}")
        connection.execute(
            sa.text(
                "UPDATE plan_kalemi SET uuid=:uuid, olusturan_kullanici_id=:creator, "
                "versiyon_no=1 WHERE id=:id"
            ),
            {
                "uuid": plan_uuid.hex if connection.dialect.name == "sqlite" else plan_uuid,
                "creator": creator_id,
                "id": plan_id,
            },
        )

    with op.batch_alter_table("plan_kalemi") as batch_op:
        batch_op.alter_column("uuid", existing_type=sa.Uuid(), nullable=False)
        batch_op.alter_column("versiyon_no", existing_type=sa.Integer(), nullable=False)
        batch_op.create_foreign_key(
            "fk_plan_kalemi_kategori_tanimi_id_kategori_tanimi",
            "kategori_tanimi",
            ["kategori_tanimi_id"],
            ["id"],
        )
        batch_op.create_foreign_key(
            "fk_plan_kalemi_olusturan_kullanici_id_kullanici",
            "kullanici",
            ["olusturan_kullanici_id"],
            ["id"],
        )
        batch_op.create_foreign_key(
            "fk_plan_kalemi_guncelleyen_kullanici_id_kullanici",
            "kullanici",
            ["guncelleyen_kullanici_id"],
            ["id"],
        )
        batch_op.create_index("ix_plan_kalemi_kategori_tanimi", ["kategori_tanimi_id"])
        batch_op.create_unique_constraint("uq_plan_kalemi_uuid", ["uuid"])
        batch_op.create_check_constraint("versiyon_no_pozitif", "versiyon_no>=1")
    op.create_index(
        "uq_plan_kalemi_normalize_kategori",
        "plan_kalemi",
        ["donem", "kategori_tanimi_id", "ad"],
        unique=True,
        sqlite_where=sa.text("kategori_tanimi_id IS NOT NULL"),
        postgresql_where=sa.text("kategori_tanimi_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_plan_kalemi_normalize_kategori", table_name="plan_kalemi")
    with op.batch_alter_table("plan_kalemi") as batch_op:
        batch_op.drop_constraint("versiyon_no_pozitif", type_="check")
        batch_op.drop_constraint("uq_plan_kalemi_uuid", type_="unique")
        batch_op.drop_index("ix_plan_kalemi_kategori_tanimi")
        batch_op.drop_constraint(
            "fk_plan_kalemi_guncelleyen_kullanici_id_kullanici", type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_plan_kalemi_olusturan_kullanici_id_kullanici", type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_plan_kalemi_kategori_tanimi_id_kategori_tanimi", type_="foreignkey"
        )
        batch_op.drop_column("versiyon_no")
        batch_op.drop_column("guncelleyen_kullanici_id")
        batch_op.drop_column("guncellenme_zamani")
        batch_op.drop_column("olusturan_kullanici_id")
        batch_op.drop_column("uuid")
        batch_op.drop_column("kategori_tanimi_id")
