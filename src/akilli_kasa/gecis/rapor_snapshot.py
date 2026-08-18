from __future__ import annotations

import hashlib
import re
import unicodedata
import uuid as uuid_lib
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import (
    aylik_ozet as legacy_monthly_summary,
)
from akilli_kasa.analiz.service import (
    borc_ozeti as legacy_debt_summary,
)
from akilli_kasa.analiz.service import (
    finans_ozeti as legacy_finance_summary,
)
from akilli_kasa.analiz.service import (
    kategori_ozeti as legacy_category_summary,
)
from akilli_kasa.domain.models import BorcKalemi, KaynakDosya
from akilli_kasa.finansal_urun.models import FinansalUrun
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.rapor_hedef.models import (
    BorcGoruntusu,
    BorcGoruntusuKalemi,
    BorcGoruntusuKaynagi,
    HesapBakiyeGoruntusu,
)
from akilli_kasa.rapor_hedef.service import rapor_kontrati

DEBT_SNAPSHOT_NAMESPACE = uuid_lib.UUID("1252cfb6-cced-4282-b0a2-6a5cded17e13")
DEBT_ITEM_NAMESPACE = uuid_lib.UUID("890d62dc-7ea3-4b6a-8ec1-55b97af93110")
DEBT_SOURCE_NAMESPACE = uuid_lib.UUID("8c8bcacf-3424-459e-acb4-1865be6b222b")


class RaporSnapshotAktarimHatasi(RuntimeError):
    """Rapor snapshot veya golge okuma mutabakat ihlalini bildirir."""


@dataclass
class RaporSnapshotSonucu:
    eklenen: dict[str, int] = field(default_factory=dict)
    borc_goruntusu_sayisi: int = 0
    borc_kalemi_sayisi: int = 0
    borc_kaynagi_sayisi: int = 0
    hesap_bakiye_goruntusu_sayisi: int = 0
    view_sayisi: int = 0
    yetim_fk_sayisi: int = 0
    uuid_set_hashleri: dict[str, str] = field(default_factory=dict)
    finans_mutabakati: bool = False
    kategori_mutabakati: bool = False
    aylik_mutabakat: bool = False
    borc_mutabakati: bool = False
    canonical_islem_degismedi: bool = False


def _uuid_hash(values: list[object]) -> str:
    return hashlib.sha256("\n".join(sorted(str(value) for value in values)).encode()).hexdigest()


def _migration_user_id(target: Session) -> int:
    value = target.scalar(
        select(Kullanici.id).where(
            Kullanici.kullanici_adi == "migration", Kullanici.kullanici_turu == "SISTEM"
        )
    )
    if value is None:
        raise RaporSnapshotAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(value)


def _normalize(value: str) -> str:
    turkish_folded = value.casefold().replace("ı", "i")
    normalized = unicodedata.normalize("NFKD", turkish_folded).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", normalized)


def _institution_map(target: Session) -> dict[str, Kurum]:
    grouped: dict[str, list[Kurum]] = defaultdict(list)
    for institution in target.scalars(select(Kurum).where(Kurum.kurum_turu == "BANKA")):
        grouped[_normalize(institution.kisa_ad)].append(institution)
    result: dict[str, Kurum] = {}
    for key, institutions in grouped.items():
        ranked = sorted(
            institutions,
            key=lambda row: int(
                target.scalar(
                    select(func.count())
                    .select_from(FinansalUrun)
                    .where(FinansalUrun.kurum_id == row.id)
                )
                or 0
            ),
            reverse=True,
        )
        if len(ranked) > 1:
            first_count = int(
                target.scalar(
                    select(func.count())
                    .select_from(FinansalUrun)
                    .where(FinansalUrun.kurum_id == ranked[0].id)
                )
                or 0
            )
            second_count = int(
                target.scalar(
                    select(func.count())
                    .select_from(FinansalUrun)
                    .where(FinansalUrun.kurum_id == ranked[1].id)
                )
                or 0
            )
            if first_count == second_count:
                raise RaporSnapshotAktarimHatasi("Ayni banka icin kurum katalogu tekillesmiyor")
        result[key] = ranked[0]
    return result


def _find_institution(institutions: dict[str, Kurum], bank_name: str) -> Kurum:
    bank_key = _normalize(bank_name)
    matches = [row for key, row in institutions.items() if key in bank_key or bank_key in key]
    if len(matches) != 1:
        raise RaporSnapshotAktarimHatasi("Borc kalemi bankasi hedef kurumla tekillesmiyor")
    return matches[0]


def _product_for_debt(target: Session, institution_id: int, debt_type: str) -> FinansalUrun | None:
    target_type = {"KREDI": "KREDI", "EK_HESAP": "EK_HESAP"}.get(debt_type)
    if target_type is None:
        return None
    products = list(
        target.scalars(
            select(FinansalUrun).where(
                FinansalUrun.kurum_id == institution_id,
                FinansalUrun.urun_turu == target_type,
            )
        )
    )
    if len(products) != 1:
        raise RaporSnapshotAktarimHatasi("Borc kalemi hedef finansal urunle tekillesmiyor")
    return products[0]


def _snapshot_key(rows: list[tuple[BorcKalemi, KaynakDosya]]) -> str:
    identities = [
        f"{source_file.sha256}:{debt.banka}:{debt.tur}:{debt.durum_tarihi.isoformat()}"
        for debt, source_file in rows
    ]
    return hashlib.sha256("\n".join(sorted(identities)).encode()).hexdigest()


def _copy_debt_snapshot(
    source: Session, target: Session, creator_id: int, inserted: defaultdict[str, int]
) -> None:
    source_rows = list(
        source.execute(
            select(BorcKalemi, KaynakDosya)
            .join(KaynakDosya, KaynakDosya.id == BorcKalemi.kaynak_dosya_id)
            .where(BorcKalemi.aktif.is_(True))
            .order_by(BorcKalemi.banka, BorcKalemi.tur, BorcKalemi.id)
        )
    )
    if not source_rows:
        return
    currencies = {debt.para_birimi for debt, _source_file in source_rows}
    if len(currencies) != 1:
        raise RaporSnapshotAktarimHatasi("Farkli para birimleri kur kaniti olmadan toplanamaz")
    currency = currencies.pop()
    snapshot_uuid = uuid_lib.uuid5(DEBT_SNAPSHOT_NAMESPACE, _snapshot_key(source_rows))
    snapshot = target.scalar(select(BorcGoruntusu).where(BorcGoruntusu.uuid == snapshot_uuid))
    if snapshot is None:
        snapshot = BorcGoruntusu(
            kesim_zamani=max(debt.durum_tarihi for debt, _source_file in source_rows),
            para_birimi=currency,
            toplam_borc=sum((debt.tutar for debt, _source_file in source_rows), Decimal("0")),
            kaynak_sistemi="LEGACY_AKTIF_BORC",
            durum="ONAYLANDI",
            aciklama="Aktif kaynakli borc kalemlerinin ayni rapor kesiti",
            uuid=snapshot_uuid,
            olusturan_kullanici_id=creator_id,
        )
        target.add(snapshot)
        target.flush()
        inserted["borc_goruntusu"] += 1
    institutions = _institution_map(target)
    target_source_files = {row.sha256: row for row in target.scalars(select(KaynakDosya))}
    for debt, source_file in source_rows:
        institution = _find_institution(institutions, debt.banka)
        product = _product_for_debt(target, institution.id, debt.tur)
        item_uuid = uuid_lib.uuid5(
            DEBT_ITEM_NAMESPACE,
            f"{snapshot_uuid}:{source_file.sha256}:{debt.banka}:{debt.tur}",
        )
        if (
            target.scalar(select(BorcGoruntusuKalemi).where(BorcGoruntusuKalemi.uuid == item_uuid))
            is None
        ):
            target.add(
                BorcGoruntusuKalemi(
                    borc_goruntusu_id=snapshot.id,
                    kurum_id=institution.id,
                    finansal_urun_id=product.id if product else None,
                    kalem_turu={
                        "KREDI_KARTI": "KART_BORCU",
                        "KREDI": "KREDI",
                        "EK_HESAP": "EK_HESAP",
                    }.get(debt.tur, "DIGER"),
                    tutar=debt.tutar,
                    para_birimi=debt.para_birimi,
                    aciklama=debt.aciklama,
                    uuid=item_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["borc_goruntusu_kalemi"] += 1
        target_source = target_source_files.get(source_file.sha256)
        if target_source is None:
            raise RaporSnapshotAktarimHatasi("Borc snapshot kaynak dosyasi hedefte bulunamadi")
        source_uuid = uuid_lib.uuid5(DEBT_SOURCE_NAMESPACE, f"{snapshot_uuid}:{target_source.uuid}")
        if (
            target.scalar(
                select(BorcGoruntusuKaynagi).where(BorcGoruntusuKaynagi.uuid == source_uuid)
            )
            is None
        ):
            target.add(
                BorcGoruntusuKaynagi(
                    borc_goruntusu_id=snapshot.id,
                    kaynak_dosya_id=target_source.id,
                    uuid=source_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["borc_goruntusu_kaynagi"] += 1
    target.flush()


def _normalized_categories(rows: list[dict]) -> list[tuple[str, Decimal, int]]:
    return sorted(
        (str(row["kategori"]), Decimal(row["tutar"]), int(row["islem_sayisi"])) for row in rows
    )


def _normalized_months(rows: list[dict]) -> list[tuple[str, Decimal, Decimal, Decimal]]:
    return sorted(
        (
            str(row["donem"]),
            Decimal(row["gelir"]),
            Decimal(row["gider"]),
            Decimal(row["net"]),
        )
        for row in rows
    )


def _normalized_debt(summary: dict) -> tuple[Decimal, list[tuple[str, str, Decimal]]]:
    return (
        Decimal(summary["toplam"]),
        sorted(
            (str(row["banka"]), str(row["tur"]), Decimal(row["tutar"]))
            for row in summary["kalemler"]
        ),
    )


def _orphan_count(target: Session) -> int:
    checks = (
        "SELECT count(*) FROM borc_goruntusu_kalemi k LEFT JOIN borc_goruntusu g "
        "ON g.id=k.borc_goruntusu_id WHERE g.id IS NULL",
        "SELECT count(*) FROM borc_goruntusu_kalemi k LEFT JOIN kurum r "
        "ON r.id=k.kurum_id WHERE r.id IS NULL",
        "SELECT count(*) FROM borc_goruntusu_kaynagi k LEFT JOIN kaynak_dosya d "
        "ON d.id=k.kaynak_dosya_id WHERE d.id IS NULL",
    )
    return sum(int(target.execute(text(statement)).scalar_one()) for statement in checks)


def verify_report_snapshot(
    source: Session, target: Session, baseline_transactions: int | None = None
) -> RaporSnapshotSonucu:
    snapshot_count = int(target.scalar(select(func.count()).select_from(BorcGoruntusu)) or 0)
    item_count = int(target.scalar(select(func.count()).select_from(BorcGoruntusuKalemi)) or 0)
    source_count = int(target.scalar(select(func.count()).select_from(BorcGoruntusuKaynagi)) or 0)
    balance_count = int(target.scalar(select(func.count()).select_from(HesapBakiyeGoruntusu)) or 0)
    source_debt_count = int(
        source.scalar(
            select(func.count()).select_from(BorcKalemi).where(BorcKalemi.aktif.is_(True))
        )
        or 0
    )
    if snapshot_count != (1 if source_debt_count else 0) or item_count != source_debt_count:
        raise RaporSnapshotAktarimHatasi("Borc snapshot kapsami kaynakla esit degil")
    source_file_count = int(
        source.scalar(
            select(func.count(func.distinct(BorcKalemi.kaynak_dosya_id))).where(
                BorcKalemi.aktif.is_(True)
            )
        )
        or 0
    )
    if source_count != source_file_count:
        raise RaporSnapshotAktarimHatasi("Borc snapshot kaynak bagi eksik")
    if balance_count:
        raise RaporSnapshotAktarimHatasi("Kaynakta kanitlanmayan hesap bakiyesi uretilmis")
    target_contract = rapor_kontrati(target, 2026)
    finance_match = target_contract["finans"] == legacy_finance_summary(source, 2026)
    expense_category_match = _normalized_categories(
        target_contract["gider_kategorileri"]
    ) == _normalized_categories(legacy_category_summary(source, "GIDER", 2026))
    income_category_match = _normalized_categories(
        target_contract["gelir_kategorileri"]
    ) == _normalized_categories(legacy_category_summary(source, "GELIR", 2026))
    monthly_match = _normalized_months(target_contract["aylar"]) == _normalized_months(
        legacy_monthly_summary(source, 2026)
    )
    debt_match = _normalized_debt(target_contract["borclar"]) == _normalized_debt(
        legacy_debt_summary(source)
    )
    if not all(
        (finance_match, expense_category_match, income_category_match, monthly_match, debt_match)
    ):
        raise RaporSnapshotAktarimHatasi("SQLite/PostgreSQL rapor golge okuma farki var")
    target_transaction_count = int(
        target.execute(text("SELECT count(*) FROM rapor_islem_v")).scalar_one()
    )
    if baseline_transactions is not None and target_transaction_count != baseline_transactions:
        raise RaporSnapshotAktarimHatasi("Canonical islem sayisi rapor diliminde degisti")
    orphan_count = _orphan_count(target)
    if orphan_count:
        raise RaporSnapshotAktarimHatasi("Rapor snapshot hedefinde yetim FK var")
    return RaporSnapshotSonucu(
        borc_goruntusu_sayisi=snapshot_count,
        borc_kalemi_sayisi=item_count,
        borc_kaynagi_sayisi=source_count,
        hesap_bakiye_goruntusu_sayisi=balance_count,
        view_sayisi=5,
        yetim_fk_sayisi=orphan_count,
        uuid_set_hashleri={
            "borc_goruntusu": _uuid_hash(list(target.scalars(select(BorcGoruntusu.uuid)))),
            "borc_goruntusu_kalemi": _uuid_hash(
                list(target.scalars(select(BorcGoruntusuKalemi.uuid)))
            ),
        },
        finans_mutabakati=finance_match,
        kategori_mutabakati=expense_category_match and income_category_match,
        aylik_mutabakat=monthly_match,
        borc_mutabakati=debt_match,
        canonical_islem_degismedi=(
            baseline_transactions is None or target_transaction_count == baseline_transactions
        ),
    )


def transfer_report_snapshot(
    source: Session, target: Session, *, fail_after: int | None = None
) -> RaporSnapshotSonucu:
    baseline_transactions = int(target.execute(text("SELECT count(*) FROM islem")).scalar_one())
    creator_id = _migration_user_id(target)
    inserted: defaultdict[str, int] = defaultdict(int)
    _copy_debt_snapshot(source, target, creator_id, inserted)
    if fail_after == 1:
        raise RaporSnapshotAktarimHatasi("Test amacli rapor snapshot aktarim kesintisi")
    result = verify_report_snapshot(source, target, baseline_transactions)
    result.eklenen = dict(inserted)
    return result
