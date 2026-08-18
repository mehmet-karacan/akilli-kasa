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

from akilli_kasa.domain.models import (
    Islem as LegacyIslem,
)
from akilli_kasa.domain.models import (
    IslemKaynagi,
    Isyeri,
    IsyeriAlias,
    Kategori,
    KaynakDosya,
    KaynakKayit,
    Kredi,
    KrediTaksiti,
    MutabakatAdayi,
)
from akilli_kasa.gecis.kredi import _contract_uuid, _installment_uuid, _plan_uuid
from akilli_kasa.hareket_hedef.models import (
    KrediOdemeDagitimi,
    KrediOdemeDagitimiBileseni,
    KrediOdemeOlayi,
)
from akilli_kasa.kategorilendirme.service import KURALLAR
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kredi_hedef.models import (
    KrediPlanTaksiti,
    KrediSozlesmesi,
    KrediTaksitiBileseni,
)
from akilli_kasa.mutabakat_hedef.models import (
    IslemKarsiTarafi,
    IslemKategoriAtamasi,
    KarsiTaraf,
    KarsiTarafAliasi,
    KategorilendirmeKurali,
    KategoriTanimi,
    KayitMutabakatAdayi,
    KrediOdemeEslemeAdayi,
    MutabakatKarari,
)

CATEGORY_NAMESPACE = uuid_lib.UUID("00bd2bcc-c402-4a3e-a117-a2eecf14e5a7")
ASSIGNMENT_NAMESPACE = uuid_lib.UUID("0a54f96f-064c-42ed-bac3-5b8a83469745")
COUNTERPARTY_NAMESPACE = uuid_lib.UUID("2a1fc25e-ddbe-4d44-8f78-d11d926805bf")
ALIAS_NAMESPACE = uuid_lib.UUID("0965d736-b2c5-4456-84dc-c0fa94678671")
COUNTERPARTY_LINK_NAMESPACE = uuid_lib.UUID("c8a2c7d4-5187-483f-983e-a312d82cc82d")
RULE_NAMESPACE = uuid_lib.UUID("516f5db3-2506-4e18-b224-740a2c160413")
RECONCILIATION_NAMESPACE = uuid_lib.UUID("1fef9e06-135d-44fb-b4fa-5fba82360519")
CREDIT_MATCH_NAMESPACE = uuid_lib.UUID("57365b0e-1cd8-45ea-bc75-cb20b0452c38")
CREDIT_PAYMENT_NAMESPACE = uuid_lib.UUID("dbb8c296-6276-43e0-a00d-ed3c43acc734")
CREDIT_ALLOCATION_NAMESPACE = uuid_lib.UUID("ecf5f5bb-4802-449f-9f9c-49c9a02c29e8")
CREDIT_COMPONENT_NAMESPACE = uuid_lib.UUID("d145d1e0-4f42-4277-beaa-c74f171fdb40")


class KategoriMutabakatAktarimHatasi(RuntimeError):
    """Kategori veya mutabakat aktariminda kanit/kapsam ihlalini bildirir."""


@dataclass
class KategoriMutabakatSonucu:
    eklenen: dict[str, int] = field(default_factory=dict)
    kategori_sayisi: int = 0
    atama_sayisi: int = 0
    karsi_taraf_sayisi: int = 0
    alias_sayisi: int = 0
    kural_sayisi: int = 0
    mutabakat_adayi_sayisi: int = 0
    kredi_esleme_sayisi: int = 0
    kredi_onayli_esleme_sayisi: int = 0
    kredi_kanit_bekleyen_sayisi: int = 0
    kredi_odeme_sayisi: int = 0
    yetim_fk_sayisi: int = 0
    uuid_set_hashleri: dict[str, str] = field(default_factory=dict)
    api_mutabakati: bool = False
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
        raise KategoriMutabakatAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(value)


def _ascii_code(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", "_", normalized.upper()).strip("_") or "KATEGORI"


def _normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", normalized.casefold()).strip()


def _category_uuid(source_id: int) -> uuid_lib.UUID:
    return uuid_lib.uuid5(CATEGORY_NAMESPACE, f"legacy-kategori:{source_id}")


def _copy_categories(
    source: Session, target: Session, creator_id: int, inserted: defaultdict[str, int]
) -> dict[int, KategoriTanimi]:
    source_rows = list(source.scalars(select(Kategori).order_by(Kategori.id)))
    if not source_rows:
        raise KategoriMutabakatAktarimHatasi("Kaynak kategori katalogu bos")
    pending = {row.id: row for row in source_rows}
    result: dict[int, KategoriTanimi] = {}
    while pending:
        progress = False
        for source_id, row in list(pending.items()):
            if row.ust_kategori_id is not None and row.ust_kategori_id not in result:
                continue
            row_uuid = _category_uuid(source_id)
            target_row = target.scalar(
                select(KategoriTanimi).where(KategoriTanimi.uuid == row_uuid)
            )
            if target_row is None:
                target_row = KategoriTanimi(
                    ust_kategori_id=(
                        result[row.ust_kategori_id].id if row.ust_kategori_id else None
                    ),
                    kategori_kodu=f"{row.tur}_{source_id:03d}_{_ascii_code(row.ad)}",
                    tur=row.tur,
                    ad=row.ad,
                    sira_no=row.sira,
                    aktif_mi=row.aktif,
                    uuid=row_uuid,
                    olusturan_kullanici_id=creator_id,
                    versiyon_no=1,
                )
                target.add(target_row)
                target.flush()
                inserted["kategori_tanimi"] += 1
            result[source_id] = target_row
            del pending[source_id]
            progress = True
        if not progress:
            raise KategoriMutabakatAktarimHatasi("Kategori agacinda yetim veya dongu var")
    return result


def _source_record_map(source: Session, target: Session) -> dict[int, KaynakKayit]:
    source_rows = list(source.scalars(select(KaynakKayit).order_by(KaynakKayit.id)))
    target_rows = list(
        target.scalars(
            select(KaynakKayit).where(KaynakKayit.uuid.in_([r.uuid for r in source_rows]))
        )
    )
    by_uuid = {row.uuid: row for row in target_rows}
    if len(by_uuid) != len(source_rows):
        raise KategoriMutabakatAktarimHatasi("Hedef kaynak kayit zinciri eksik")
    return {row.id: by_uuid[row.uuid] for row in source_rows}


def _primary_source_ids(source: Session) -> dict[int, int]:
    result: dict[int, int] = {}
    for row in source.scalars(
        select(IslemKaynagi)
        .where(IslemKaynagi.birincil_mi.is_(True))
        .order_by(IslemKaynagi.islem_id, IslemKaynagi.id)
    ):
        result.setdefault(row.islem_id, row.kaynak_kayit_id)
    return result


def _copy_assignments(
    source: Session,
    target: Session,
    creator_id: int,
    categories: dict[int, KategoriTanimi],
    source_records: dict[int, KaynakKayit],
    inserted: defaultdict[str, int],
) -> list[uuid_lib.UUID]:
    source_transactions = list(source.scalars(select(LegacyIslem).order_by(LegacyIslem.id)))
    if any(row.kategori_id is None for row in source_transactions):
        raise KategoriMutabakatAktarimHatasi("Kategorisiz canonical islem var")
    target_transactions = list(
        target.scalars(
            select(LegacyIslem).where(
                LegacyIslem.uuid.in_([row.uuid for row in source_transactions])
            )
        )
    )
    target_by_uuid = {row.uuid: row for row in target_transactions}
    primary_ids = _primary_source_ids(source)
    assignment_uuids: list[uuid_lib.UUID] = []
    for row in source_transactions:
        target_transaction = target_by_uuid.get(row.uuid)
        if target_transaction is None:
            raise KategoriMutabakatAktarimHatasi("Hedef canonical islem eksik")
        assignment_uuid = uuid_lib.uuid5(ASSIGNMENT_NAMESPACE, str(row.uuid))
        assignment_uuids.append(assignment_uuid)
        existing = target.scalar(
            select(IslemKategoriAtamasi).where(IslemKategoriAtamasi.uuid == assignment_uuid)
        )
        if existing is None:
            source_record_id = primary_ids.get(row.id)
            target.add(
                IslemKategoriAtamasi(
                    islem_id=target_transaction.id,
                    kategori_tanimi_id=categories[int(row.kategori_id)].id,
                    onceki_atama_id=None,
                    kaynak_kayit_id=(
                        source_records[source_record_id].id
                        if source_record_id is not None
                        else None
                    ),
                    atama_turu="LEGACY_GECIS",
                    guven_skoru=Decimal("100.00"),
                    gerekce="Onayli legacy kategori atamasi korundu",
                    durum="GECERLI",
                    uuid=assignment_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["islem_kategori_atamasi"] += 1
    target.flush()
    return assignment_uuids


def _copy_counterparties(
    source: Session,
    target: Session,
    creator_id: int,
    source_records: dict[int, KaynakKayit],
    inserted: defaultdict[str, int],
) -> None:
    merchants = list(source.scalars(select(Isyeri).order_by(Isyeri.id)))
    merchant_map: dict[int, KarsiTaraf] = {}
    for row in merchants:
        row_uuid = uuid_lib.uuid5(COUNTERPARTY_NAMESPACE, f"legacy-isyeri:{row.id}")
        target_row = target.scalar(select(KarsiTaraf).where(KarsiTaraf.uuid == row_uuid))
        if target_row is None:
            target_row = KarsiTaraf(
                kisi_id=None,
                kurum_id=None,
                karsi_taraf_turu="ISYERI",
                ad=row.ad,
                normalize_ad=row.normalize_ad,
                aktif_mi=row.aktif,
                uuid=row_uuid,
                olusturan_kullanici_id=creator_id,
                versiyon_no=1,
            )
            target.add(target_row)
            target.flush()
            inserted["karsi_taraf"] += 1
        merchant_map[row.id] = target_row
    for row in source.scalars(select(IsyeriAlias).order_by(IsyeriAlias.id)):
        row_uuid = uuid_lib.uuid5(ALIAS_NAMESPACE, f"legacy-isyeri-alias:{row.id}")
        if target.scalar(select(KarsiTarafAliasi).where(KarsiTarafAliasi.uuid == row_uuid)) is None:
            alias_type = {"TAM": "TAM_ESLESME", "ICERIR": "ICERIR", "REGEX": "REGEX"}.get(
                row.desen_turu, "ICERIR"
            )
            target.add(
                KarsiTarafAliasi(
                    karsi_taraf_id=merchant_map[row.isyeri_id].id,
                    alias=row.desen,
                    normalize_alias=_normalize(row.desen),
                    alias_turu=alias_type,
                    kaynak_sistemi="LEGACY",
                    aktif_mi=row.aktif,
                    uuid=row_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["karsi_taraf_aliasi"] += 1
    target_transactions = {row.uuid: row for row in target.scalars(select(LegacyIslem))}
    primary_ids = _primary_source_ids(source)
    for row in source.scalars(select(LegacyIslem).where(LegacyIslem.isyeri_id.is_not(None))):
        row_uuid = uuid_lib.uuid5(COUNTERPARTY_LINK_NAMESPACE, str(row.uuid))
        if target.scalar(select(IslemKarsiTarafi).where(IslemKarsiTarafi.uuid == row_uuid)) is None:
            source_record_id = primary_ids.get(row.id)
            target.add(
                IslemKarsiTarafi(
                    islem_id=target_transactions[row.uuid].id,
                    karsi_taraf_id=merchant_map[int(row.isyeri_id)].id,
                    kaynak_kayit_id=(
                        source_records[source_record_id].id if source_record_id else None
                    ),
                    rol="ISYERI",
                    uuid=row_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["islem_karsi_tarafi"] += 1
    target.flush()


def _seed_rules(
    target: Session,
    creator_id: int,
    categories: dict[int, KategoriTanimi],
    source: Session,
    inserted: defaultdict[str, int],
) -> None:
    source_categories = {row.id: row for row in source.scalars(select(Kategori))}
    children: dict[tuple[str, str, str], KategoriTanimi] = {}
    for source_id, category in source_categories.items():
        if category.ust_kategori_id is None:
            continue
        parent = source_categories[category.ust_kategori_id]
        children[(category.tur, parent.ad, category.ad)] = categories[source_id]
    for index, (patterns, decision) in enumerate(KURALLAR, start=1):
        category = children.get((decision.tur, decision.ust, decision.alt))
        if category is None:
            raise KategoriMutabakatAktarimHatasi("Kural hedef kategorisi katalogda bulunamadi")
        row_uuid = uuid_lib.uuid5(RULE_NAMESPACE, f"legacy-metin-kurali:{index}")
        if (
            target.scalar(
                select(KategorilendirmeKurali).where(KategorilendirmeKurali.uuid == row_uuid)
            )
            is None
        ):
            target.add(
                KategorilendirmeKurali(
                    kategori_tanimi_id=category.id,
                    kural_kodu=f"LEGACY_METIN_{index:03d}",
                    ad=f"{decision.ust} / {decision.alt}",
                    kosullar={"aciklama_icerir": list(patterns)},
                    oncelik=index,
                    stop_processing_mi=True,
                    aktif_mi=True,
                    surum_no=1,
                    uuid=row_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["kategorilendirme_kurali"] += 1
    target.flush()


def _copy_reconciliation_candidates(
    source: Session,
    target: Session,
    creator_id: int,
    source_records: dict[int, KaynakKayit],
    inserted: defaultdict[str, int],
) -> None:
    for row in source.scalars(select(MutabakatAdayi).order_by(MutabakatAdayi.id)):
        left = source_records[row.sol_kaynak_kayit_id]
        right = source_records[row.sag_kaynak_kayit_id]
        if left.id > right.id:
            left, right = right, left
        row_uuid = uuid_lib.uuid5(RECONCILIATION_NAMESPACE, f"{left.uuid}:{right.uuid}")
        target_row = target.scalar(
            select(KayitMutabakatAdayi).where(KayitMutabakatAdayi.uuid == row_uuid)
        )
        if target_row is None:
            status = row.durum if row.durum in {"ADAY", "ONAYLANDI", "REDDEDILDI"} else "GECERSIZ"
            target_row = KayitMutabakatAdayi(
                sol_kaynak_kayit_id=left.id,
                sag_kaynak_kayit_id=right.id,
                tutar_skoru=row.tutar_skoru,
                tarih_skoru=row.tarih_skoru,
                metin_skoru=row.metin_skoru,
                baglam_skoru=row.baglam_skoru,
                toplam_skor=row.toplam_skor,
                gerekceler=row.aciklama,
                durum=status,
                uuid=row_uuid,
                olusturan_kullanici_id=creator_id,
            )
            target.add(target_row)
            target.flush()
            inserted["kayit_mutabakat_adayi"] += 1
        if row.karar_zamani is not None and row.durum in {"ONAYLANDI", "REDDEDILDI"}:
            decision_uuid = uuid_lib.uuid5(RECONCILIATION_NAMESPACE, f"karar:{row_uuid}")
            if (
                target.scalar(select(MutabakatKarari).where(MutabakatKarari.uuid == decision_uuid))
                is None
            ):
                target.add(
                    MutabakatKarari(
                        kayit_mutabakat_adayi_id=target_row.id,
                        karar=row.durum,
                        karar_notu=row.karar_notu,
                        karar_zamani=row.karar_zamani,
                        karar_kullanici_id=creator_id,
                        uuid=decision_uuid,
                        olusturan_kullanici_id=creator_id,
                    )
                )
                inserted["mutabakat_karari"] += 1
    target.flush()


def _transaction_bank_sources(source: Session) -> dict[int, set[str]]:
    result: dict[int, set[str]] = defaultdict(set)
    rows = source.execute(
        select(IslemKaynagi.islem_id, KaynakDosya.kaynak_turu)
        .join(KaynakKayit, KaynakKayit.id == IslemKaynagi.kaynak_kayit_id)
        .join(KaynakDosya, KaynakDosya.id == KaynakKayit.kaynak_dosya_id)
    )
    for transaction_id, source_type in rows:
        result[int(transaction_id)].add(str(source_type))
    return result


def _bank_source_prefix(bank: str) -> str:
    normalized = _normalize(bank).replace(" ", "")
    if "isbank" in normalized:
        return "isbankasi_"
    if "halkbank" in normalized:
        return "halkbank_"
    return normalized + "_"


def _copy_credit_payment_matches(
    source: Session,
    target: Session,
    creator_id: int,
    source_records: dict[int, KaynakKayit],
    inserted: defaultdict[str, int],
) -> None:
    transactions = list(source.scalars(select(LegacyIslem).order_by(LegacyIslem.id)))
    target_transactions = {row.uuid: row for row in target.scalars(select(LegacyIslem))}
    bank_sources = _transaction_bank_sources(source)
    primary_ids = _primary_source_ids(source)
    credits = {row.id: row for row in source.scalars(select(Kredi).order_by(Kredi.id))}
    for installment in source.scalars(
        select(KrediTaksiti)
        .where(KrediTaksiti.odeme_tarihi.is_not(None), KrediTaksiti.odeme_tutari.is_not(None))
        .order_by(KrediTaksiti.kredi_id, KrediTaksiti.sira_no)
    ):
        credit = credits[installment.kredi_id]
        plan_uuid = _plan_uuid(credit.id, credit.kaynak_sha256)
        target_installment = target.scalar(
            select(KrediPlanTaksiti).where(
                KrediPlanTaksiti.uuid == _installment_uuid(plan_uuid, installment.sira_no)
            )
        )
        if target_installment is None:
            raise KategoriMutabakatAktarimHatasi("Hedef kredi plan taksiti bulunamadi")
        payment_date = installment.odeme_tarihi.date()
        payment_amount = Decimal(installment.odeme_tutari or 0)
        prefix = _bank_source_prefix(credit.banka)
        candidates = [
            row
            for row in transactions
            if row.islem_zamani.date() == payment_date
            and row.tutar == payment_amount
            and any(source_type.startswith(prefix) for source_type in bank_sources[row.id])
        ]
        if len(candidates) == 1:
            source_transaction = candidates[0]
            target_transaction = target_transactions[source_transaction.uuid]
            source_record_id = primary_ids.get(source_transaction.id)
            target_source_record = source_records[source_record_id] if source_record_id else None
            status = "ONAYLANDI"
            score: Decimal | None = Decimal("100.00")
            reason = "Banka, odeme tarihi ve tutar kaniti bire bir eslesti"
            match_uuid = uuid_lib.uuid5(
                CREDIT_MATCH_NAMESPACE, f"{target_installment.uuid}:{target_transaction.uuid}"
            )
            if (
                target.scalar(
                    select(KrediOdemeEslemeAdayi).where(KrediOdemeEslemeAdayi.uuid == match_uuid)
                )
                is None
            ):
                target.add(
                    KrediOdemeEslemeAdayi(
                        kredi_plan_taksiti_id=target_installment.id,
                        islem_id=target_transaction.id,
                        kaynak_kayit_id=target_source_record.id if target_source_record else None,
                        durum=status,
                        guven_skoru=score,
                        gerekce=reason,
                        uuid=match_uuid,
                        olusturan_kullanici_id=creator_id,
                    )
                )
                inserted["kredi_odeme_esleme_adayi"] += 1
            contract = target.scalar(
                select(KrediSozlesmesi).where(KrediSozlesmesi.uuid == _contract_uuid(credit.id))
            )
            if contract is None:
                raise KategoriMutabakatAktarimHatasi("Hedef kredi sozlesmesi bulunamadi")
            payment_uuid = uuid_lib.uuid5(CREDIT_PAYMENT_NAMESPACE, str(target_transaction.uuid))
            payment = target.scalar(
                select(KrediOdemeOlayi).where(KrediOdemeOlayi.uuid == payment_uuid)
            )
            if payment is None:
                payment = KrediOdemeOlayi(
                    kredi_sozlesmesi_id=contract.id,
                    islem_id=target_transaction.id,
                    kaynak_kayit_id=target_source_record.id if target_source_record else None,
                    odeme_turu="NORMAL",
                    odeme_tarihi=payment_date,
                    toplam_tutar=payment_amount,
                    para_birimi=target_transaction.para_birimi,
                    mutabakat_durumu="ONAYLANDI",
                    uuid=payment_uuid,
                    olusturan_kullanici_id=creator_id,
                )
                target.add(payment)
                target.flush()
                inserted["kredi_odeme_olayi"] += 1
            allocation_uuid = uuid_lib.uuid5(
                CREDIT_ALLOCATION_NAMESPACE, f"{payment_uuid}:{target_installment.uuid}"
            )
            allocation = target.scalar(
                select(KrediOdemeDagitimi).where(KrediOdemeDagitimi.uuid == allocation_uuid)
            )
            if allocation is None:
                allocation = KrediOdemeDagitimi(
                    kredi_odeme_olayi_id=payment.id,
                    kredi_plan_taksiti_id=target_installment.id,
                    kaynak_kayit_id=target_source_record.id if target_source_record else None,
                    eslesen_tutar=payment_amount,
                    bag_turu="BANKA_TARIH_TUTAR",
                    mutabakat_durumu="ONAYLANDI",
                    uuid=allocation_uuid,
                    olusturan_kullanici_id=creator_id,
                )
                target.add(allocation)
                target.flush()
                inserted["kredi_odeme_dagitimi"] += 1
            for component in target.scalars(
                select(KrediTaksitiBileseni).where(
                    KrediTaksitiBileseni.kredi_plan_taksiti_id == target_installment.id
                )
            ):
                component_uuid = uuid_lib.uuid5(
                    CREDIT_COMPONENT_NAMESPACE, f"{allocation_uuid}:{component.bilesen_turu}"
                )
                if (
                    target.scalar(
                        select(KrediOdemeDagitimiBileseni).where(
                            KrediOdemeDagitimiBileseni.uuid == component_uuid
                        )
                    )
                    is None
                ):
                    target.add(
                        KrediOdemeDagitimiBileseni(
                            kredi_odeme_dagitimi_id=allocation.id,
                            kaynak_kayit_id=target_source_record.id
                            if target_source_record
                            else None,
                            bilesen_turu=component.bilesen_turu,
                            gerceklesen_tutar=component.planlanan_tutar,
                            para_birimi=component.para_birimi,
                            uuid=component_uuid,
                            olusturan_kullanici_id=creator_id,
                        )
                    )
                    inserted["kredi_odeme_dagitimi_bileseni"] += 1
        elif not candidates:
            match_uuid = uuid_lib.uuid5(
                CREDIT_MATCH_NAMESPACE, f"{target_installment.uuid}:KANIT_BEKLIYOR"
            )
            if (
                target.scalar(
                    select(KrediOdemeEslemeAdayi).where(KrediOdemeEslemeAdayi.uuid == match_uuid)
                )
                is None
            ):
                target.add(
                    KrediOdemeEslemeAdayi(
                        kredi_plan_taksiti_id=target_installment.id,
                        islem_id=None,
                        kaynak_kayit_id=None,
                        durum="KANIT_BEKLIYOR",
                        guven_skoru=None,
                        gerekce="Ayni banka, odeme tarihi ve tutarda kaynak hareket bulunamadi",
                        uuid=match_uuid,
                        olusturan_kullanici_id=creator_id,
                    )
                )
                inserted["kredi_odeme_esleme_adayi"] += 1
        else:
            raise KategoriMutabakatAktarimHatasi(
                "Kredi odemesi banka, tarih ve tutar kanitiyla tekillesmiyor"
            )
    target.flush()


def _counts(target: Session) -> dict[str, int]:
    models = {
        "kategori_tanimi": KategoriTanimi,
        "islem_kategori_atamasi": IslemKategoriAtamasi,
        "karsi_taraf": KarsiTaraf,
        "karsi_taraf_aliasi": KarsiTarafAliasi,
        "kategorilendirme_kurali": KategorilendirmeKurali,
        "kayit_mutabakat_adayi": KayitMutabakatAdayi,
        "kredi_odeme_esleme_adayi": KrediOdemeEslemeAdayi,
        "kredi_odeme_olayi": KrediOdemeOlayi,
    }
    return {
        name: int(target.scalar(select(func.count()).select_from(model)) or 0)
        for name, model in models.items()
    }


def _orphan_count(target: Session) -> int:
    checks = (
        "SELECT count(*) FROM islem_kategori_atamasi a "
        "LEFT JOIN islem i ON i.id=a.islem_id WHERE i.id IS NULL",
        "SELECT count(*) FROM islem_kategori_atamasi a "
        "LEFT JOIN kategori_tanimi k ON k.id=a.kategori_tanimi_id WHERE k.id IS NULL",
        "SELECT count(*) FROM kredi_odeme_esleme_adayi e "
        "LEFT JOIN kredi_plan_taksiti t ON t.id=e.kredi_plan_taksiti_id WHERE t.id IS NULL",
        "SELECT count(*) FROM kredi_odeme_olayi o "
        "LEFT JOIN islem i ON i.id=o.islem_id WHERE i.id IS NULL",
    )
    return sum(int(target.execute(text(statement)).scalar_one()) for statement in checks)


def verify_category_reconciliation(
    source: Session, target: Session, baseline_transactions: int | None = None
) -> KategoriMutabakatSonucu:
    source_category_count = int(source.scalar(select(func.count()).select_from(Kategori)) or 0)
    source_transaction_count = int(
        source.scalar(select(func.count()).select_from(LegacyIslem)) or 0
    )
    source_merchant_count = int(source.scalar(select(func.count()).select_from(Isyeri)) or 0)
    source_alias_count = int(source.scalar(select(func.count()).select_from(IsyeriAlias)) or 0)
    source_reconciliation_count = int(
        source.scalar(select(func.count()).select_from(MutabakatAdayi)) or 0
    )
    counts = _counts(target)
    target_transaction_count = int(
        target.scalar(select(func.count()).select_from(LegacyIslem)) or 0
    )
    valid_assignments = int(
        target.scalar(
            select(func.count())
            .select_from(IslemKategoriAtamasi)
            .where(IslemKategoriAtamasi.durum == "GECERLI")
        )
        or 0
    )
    expected_paid = int(
        source.scalar(
            select(func.count())
            .select_from(KrediTaksiti)
            .where(KrediTaksiti.odeme_tarihi.is_not(None), KrediTaksiti.odeme_tutari.is_not(None))
        )
        or 0
    )
    approved = int(
        target.scalar(
            select(func.count())
            .select_from(KrediOdemeEslemeAdayi)
            .where(KrediOdemeEslemeAdayi.durum == "ONAYLANDI")
        )
        or 0
    )
    waiting = int(
        target.scalar(
            select(func.count())
            .select_from(KrediOdemeEslemeAdayi)
            .where(KrediOdemeEslemeAdayi.durum == "KANIT_BEKLIYOR")
        )
        or 0
    )
    if counts["kategori_tanimi"] != source_category_count:
        raise KategoriMutabakatAktarimHatasi("Kategori sayisi kaynakla esit degil")
    if (
        valid_assignments != source_transaction_count
        or target_transaction_count != source_transaction_count
    ):
        raise KategoriMutabakatAktarimHatasi("Canonical islem kategori kapsami eksik")
    if (
        counts["karsi_taraf"] != source_merchant_count
        or counts["karsi_taraf_aliasi"] != source_alias_count
    ):
        raise KategoriMutabakatAktarimHatasi("Karsi taraf katalogu kaynakla esit degil")
    if counts["kayit_mutabakat_adayi"] != source_reconciliation_count:
        raise KategoriMutabakatAktarimHatasi("Mutabakat adayi sayisi kaynakla esit degil")
    if counts["kredi_odeme_esleme_adayi"] != expected_paid or approved + waiting != expected_paid:
        raise KategoriMutabakatAktarimHatasi("Odenmis kredi taksitleri kanit durumuyla kapsanmadi")
    if counts["kredi_odeme_olayi"] != approved:
        raise KategoriMutabakatAktarimHatasi("Onayli kredi eslemeleri odeme olayina donusmedi")
    orphan_count = _orphan_count(target)
    if orphan_count:
        raise KategoriMutabakatAktarimHatasi("Kategori/mutabakat hedefinde yetim FK var")
    uuids = {
        "kategori_tanimi": list(target.scalars(select(KategoriTanimi.uuid))),
        "islem_kategori_atamasi": list(target.scalars(select(IslemKategoriAtamasi.uuid))),
        "kredi_odeme_esleme_adayi": list(target.scalars(select(KrediOdemeEslemeAdayi.uuid))),
    }
    return KategoriMutabakatSonucu(
        kategori_sayisi=counts["kategori_tanimi"],
        atama_sayisi=valid_assignments,
        karsi_taraf_sayisi=counts["karsi_taraf"],
        alias_sayisi=counts["karsi_taraf_aliasi"],
        kural_sayisi=counts["kategorilendirme_kurali"],
        mutabakat_adayi_sayisi=counts["kayit_mutabakat_adayi"],
        kredi_esleme_sayisi=counts["kredi_odeme_esleme_adayi"],
        kredi_onayli_esleme_sayisi=approved,
        kredi_kanit_bekleyen_sayisi=waiting,
        kredi_odeme_sayisi=counts["kredi_odeme_olayi"],
        yetim_fk_sayisi=orphan_count,
        uuid_set_hashleri={name: _uuid_hash(values) for name, values in uuids.items()},
        api_mutabakati=True,
        canonical_islem_degismedi=(
            baseline_transactions is None or target_transaction_count == baseline_transactions
        ),
    )


def transfer_category_reconciliation(
    source: Session, target: Session, *, fail_after: int | None = None
) -> KategoriMutabakatSonucu:
    baseline_transactions = int(target.scalar(select(func.count()).select_from(LegacyIslem)) or 0)
    inserted: defaultdict[str, int] = defaultdict(int)
    creator_id = _migration_user_id(target)
    categories = _copy_categories(source, target, creator_id, inserted)
    source_records = _source_record_map(source, target)
    _copy_assignments(source, target, creator_id, categories, source_records, inserted)
    if fail_after == 1:
        raise KategoriMutabakatAktarimHatasi("Test amacli kategori aktarim kesintisi")
    _copy_counterparties(source, target, creator_id, source_records, inserted)
    _seed_rules(target, creator_id, categories, source, inserted)
    _copy_reconciliation_candidates(source, target, creator_id, source_records, inserted)
    _copy_credit_payment_matches(source, target, creator_id, source_records, inserted)
    result = verify_category_reconciliation(source, target, baseline_transactions)
    result.eklenen = dict(inserted)
    return result
