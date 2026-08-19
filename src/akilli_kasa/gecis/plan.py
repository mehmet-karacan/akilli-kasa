"""Plan kalemlerini normalize PostgreSQL hedefe idempotent aktar."""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import PlanKalemi
from akilli_kasa.gecis.kategori_mutabakat import _category_uuid
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.mutabakat_hedef.models import KategoriTanimi
from akilli_kasa.planlama.service import _normalize_plan_durumu, plan_durumu


class PlanAktarimHatasi(RuntimeError):
    """Plan aktarim kapsam veya semantik ihlalini bildirir."""


@dataclass
class PlanAktarimSonucu:
    plan_sayisi: int
    eklenen_plan_sayisi: int = 0
    api_mutabakati: bool = False


def _migration_user_id(target: Session) -> int:
    user_id = target.scalar(
        select(Kullanici.id).where(
            Kullanici.kullanici_adi == "migration",
            Kullanici.kullanici_turu == "SISTEM",
        )
    )
    if user_id is None:
        raise PlanAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(user_id)


def _target_category_id(target: Session, source_category_id: int | None) -> int | None:
    if source_category_id is None:
        return None
    target_id = target.scalar(
        select(KategoriTanimi.id).where(KategoriTanimi.uuid == _category_uuid(source_category_id))
    )
    if target_id is None:
        raise PlanAktarimHatasi("Plan kaleminin normalize hedef kategorisi bulunamadi")
    return int(target_id)


def _timestamp(value: datetime) -> str:
    aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return aware.isoformat()


def _semantic_row(row: PlanKalemi) -> tuple[object, ...]:
    return (
        row.ad,
        row.donem,
        Decimal(row.hedef_tutar),
        row.para_birimi,
        row.aktif,
        _timestamp(row.olusturulma_zamani),
    )


def _api_row(row: dict[str, object]) -> tuple[object, ...]:
    return (
        row["ad"],
        Decimal(str(row["hedef_tutar"])),
        Decimal(str(row["harcanan"])),
        Decimal(str(row["kalan"])),
    )


def verify_plans(source: Session, target: Session) -> PlanAktarimSonucu:
    source_rows = list(source.scalars(select(PlanKalemi).order_by(PlanKalemi.uuid)))
    target_rows = list(target.scalars(select(PlanKalemi).order_by(PlanKalemi.uuid)))
    if {row.uuid for row in source_rows} != {row.uuid for row in target_rows}:
        raise PlanAktarimHatasi("Plan UUID kapsami hedefle uyusmuyor")

    target_by_uuid = {row.uuid: row for row in target_rows}
    for source_row in source_rows:
        target_row = target_by_uuid[source_row.uuid]
        category_id = _target_category_id(target, source_row.kategori_id)
        if _semantic_row(source_row) != _semantic_row(target_row):
            raise PlanAktarimHatasi("Plan kalemi semantigi hedefle uyusmuyor")
        if target_row.kategori_id is not None or target_row.kategori_tanimi_id != category_id:
            raise PlanAktarimHatasi("Plan kalemi kategori bagi hedefle uyusmuyor")
    for period in sorted({row.donem for row in source_rows}):
        source_api = sorted(_api_row(row) for row in plan_durumu(source, period))
        target_api = sorted(_api_row(row) for row in _normalize_plan_durumu(target, period))
        if source_api != target_api:
            raise PlanAktarimHatasi(f"Plan API golge okumasi {period} doneminde uyusmuyor")
    return PlanAktarimSonucu(plan_sayisi=len(target_rows), api_mutabakati=True)


def transfer_plans(
    source: Session,
    target: Session,
    *,
    fail_after: int | None = None,
) -> PlanAktarimSonucu:
    creator_id = _migration_user_id(target)
    added = 0
    for source_row in source.scalars(select(PlanKalemi).order_by(PlanKalemi.id)):
        category_id = _target_category_id(target, source_row.kategori_id)
        target_row = target.scalar(select(PlanKalemi).where(PlanKalemi.uuid == source_row.uuid))
        if target_row is None:
            target.add(
                PlanKalemi(
                    ad=source_row.ad,
                    donem=source_row.donem,
                    hedef_tutar=source_row.hedef_tutar,
                    para_birimi=source_row.para_birimi,
                    kategori_id=None,
                    kategori_tanimi_id=category_id,
                    aktif=source_row.aktif,
                    uuid=source_row.uuid,
                    olusturulma_zamani=source_row.olusturulma_zamani,
                    olusturan_kullanici_id=creator_id,
                    versiyon_no=1,
                )
            )
            target.flush()
            added += 1
            if fail_after is not None and added >= fail_after:
                raise PlanAktarimHatasi("Plan aktarimi hata enjeksiyonunda durduruldu")

    target.flush()
    result = verify_plans(source, target)
    result.eklenen_plan_sayisi = added
    return result
