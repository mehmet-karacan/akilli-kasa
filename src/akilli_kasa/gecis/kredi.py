from __future__ import annotations

import hashlib
import mimetypes
import re
import unicodedata
import uuid as uuid_lib
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import (
    BorcKalemi,
    Hesap,
    Islem,
    KaynakDosya,
    Kredi,
    KrediTaksiti,
)
from akilli_kasa.finansal_urun.models import FinansalUrun
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kredi_hedef.models import (
    KrediDurumGoruntusu,
    KrediOdemePlani,
    KrediPlanTaksiti,
    KrediSozlesmesi,
    KrediTaksitiBileseni,
)

KREDI_UUID_NAMESPACE = uuid_lib.UUID("f0820c37-16bf-49e1-b6dd-b0bd5a284448")
PLAN_UUID_NAMESPACE = uuid_lib.UUID("251836d6-95b3-4f8c-a529-ecc12e61ac79")
TAKSIT_UUID_NAMESPACE = uuid_lib.UUID("6f06bf3e-c81c-4cef-b47d-66cd081d3c44")
BILESEN_UUID_NAMESPACE = uuid_lib.UUID("a9678a51-e660-47ba-a2a9-56aaec735369")
DURUM_UUID_NAMESPACE = uuid_lib.UUID("fdef3255-dfd6-4d96-a092-bf4fc65bccbe")


class KrediAktarimHatasi(RuntimeError):
    """Kredi aktarim kapsam veya mutabakat ihlalini bildirir."""


@dataclass
class KrediAktarimSonucu:
    eklenen: dict[str, int] = field(default_factory=dict)
    kredi_sayisi: int = 0
    plan_sayisi: int = 0
    taksit_sayisi: int = 0
    bilesen_sayisi: int = 0
    durum_sayisi: int = 0
    kaynak_dosya_sayisi: int = 0
    yetim_fk_sayisi: int = 0
    uuid_set_hashleri: dict[str, str] = field(default_factory=dict)
    api_mutabakati: bool = False
    canonical_islem_degismedi: bool = False


@dataclass(frozen=True)
class KrediAktarimKapsami:
    kanit_koku: Path


def _uuid_hash(values: list[object]) -> str:
    return hashlib.sha256("\n".join(sorted(str(value) for value in values)).encode()).hexdigest()


def _migration_user_id(target: Session) -> int:
    value = target.scalar(
        select(Kullanici.id).where(
            Kullanici.kullanici_adi == "migration", Kullanici.kullanici_turu == "SISTEM"
        )
    )
    if value is None:
        raise KrediAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(value)


def _credits(source: Session) -> list[Kredi]:
    rows = list(source.scalars(select(Kredi).order_by(Kredi.id)))
    if not rows:
        raise KrediAktarimHatasi("Kaynak kredi kaydi bulunamadi")
    return rows


def _normalized_bank_name(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    normalized = re.sub(r"[^a-z0-9]", "", ascii_value.casefold())
    if "isbank" in normalized:
        return "ISBANKASI"
    if "halkbank" in normalized:
        return "HALKBANK"
    return normalized.upper()


def _debts(source: Session, credits: list[Kredi]) -> dict[int, BorcKalemi]:
    rows = list(
        source.scalars(
            select(BorcKalemi)
            .where(BorcKalemi.tur == "KREDI", BorcKalemi.aktif.is_(True))
            .order_by(BorcKalemi.id)
        )
    )
    result: dict[int, BorcKalemi] = {}
    for credit in credits:
        bank_code = _normalized_bank_name(credit.banka)
        matches = [row for row in rows if _normalized_bank_name(row.banka) == bank_code]
        if len(matches) != 1:
            raise KrediAktarimHatasi("Kredi ile guncel borc kaniti bire bir eslesmiyor")
        result[credit.id] = matches[0]
    if len({row.id for row in result.values()}) != len(rows):
        raise KrediAktarimHatasi("Kapsam disinda veya birden cok krediye bagli borc kaniti var")
    return result


def _evidence_paths(root: Path, digests: set[str]) -> dict[str, Path]:
    if not root.is_dir():
        raise KrediAktarimHatasi("Kredi kanit koku bulunamadi")
    found: dict[str, Path] = {}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in digests:
            if digest in found and found[digest] != path:
                raise KrediAktarimHatasi("Ayni kredi kaniti birden cok dosya yolunda bulundu")
            found[digest] = path
    if set(found) != digests:
        raise KrediAktarimHatasi("Kredi plan kanit dosyasi eksik")
    return found


def _source_file_from_path(
    target: Session,
    digest: str,
    path: Path,
    root: Path,
    source_type: str,
    source_uuid: uuid_lib.UUID | None,
) -> tuple[KaynakDosya, bool]:
    existing = target.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == digest))
    if existing is not None:
        return existing, False
    relative = path.resolve().relative_to(root.resolve())
    row = KaynakDosya(
        sha256=digest,
        orijinal_ad=path.name,
        saklanan_yol=relative.as_posix(),
        kaynak_turu=source_type,
        mime_turu=mimetypes.guess_type(path.name)[0],
        boyut_bayt=path.stat().st_size,
        durum="ISLENDI",
        parser_adi="legacy-kredi-gecisi",
        parser_surumu="1",
        uuid=source_uuid or uuid_lib.uuid4(),
    )
    target.add(row)
    target.flush()
    return row, True


def _source_file_from_row(target: Session, source_row: KaynakDosya) -> tuple[KaynakDosya, bool]:
    existing = target.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == source_row.sha256))
    if existing is not None:
        return existing, False
    row = KaynakDosya(
        sha256=source_row.sha256,
        orijinal_ad=source_row.orijinal_ad,
        saklanan_yol=source_row.saklanan_yol,
        kaynak_turu=source_row.kaynak_turu,
        mime_turu=source_row.mime_turu,
        boyut_bayt=source_row.boyut_bayt,
        durum=source_row.durum,
        parser_adi=source_row.parser_adi,
        parser_surumu=source_row.parser_surumu,
        olusturulma_zamani=source_row.olusturulma_zamani,
        islenme_zamani=source_row.islenme_zamani,
        hata_ozeti=source_row.hata_ozeti,
        uuid=source_row.uuid,
    )
    target.add(row)
    target.flush()
    return row, True


def _contract_uuid(source_id: int) -> uuid_lib.UUID:
    return uuid_lib.uuid5(KREDI_UUID_NAMESPACE, f"legacy-kredi:{source_id}")


def _plan_uuid(source_id: int, digest: str) -> uuid_lib.UUID:
    return uuid_lib.uuid5(PLAN_UUID_NAMESPACE, f"legacy-kredi:{source_id}:{digest}")


def _installment_uuid(plan_uuid: uuid_lib.UUID, sequence: int) -> uuid_lib.UUID:
    return uuid_lib.uuid5(TAKSIT_UUID_NAMESPACE, f"{plan_uuid}:{sequence}")


def _component_uuid(installment_uuid: uuid_lib.UUID, component_type: str) -> uuid_lib.UUID:
    return uuid_lib.uuid5(BILESEN_UUID_NAMESPACE, f"{installment_uuid}:{component_type}")


def _snapshot_uuid(contract_uuid: uuid_lib.UUID, source_key: str) -> uuid_lib.UUID:
    return uuid_lib.uuid5(DURUM_UUID_NAMESPACE, f"{contract_uuid}:{source_key}")


def _component_values(row: KrediTaksiti) -> list[tuple[str, Decimal, str]]:
    additive = row.anapara + row.faiz + row.kkdf + row.bsmv
    if additive == row.taksit_tutari:
        values = [
            ("ANAPARA", row.anapara, "EKLE"),
            ("FAIZ", row.faiz, "EKLE"),
            ("KKDF", row.kkdf, "EKLE"),
            ("BSMV", row.bsmv, "EKLE"),
        ]
        return [(kind, value, effect) for kind, value, effect in values if value != 0]
    if (
        row.finansman_maliyeti is not None
        and row.faiz == row.kkdf == row.bsmv == 0
        and row.anapara - row.finansman_maliyeti == row.taksit_tutari
    ):
        return [
            ("ANAPARA", row.anapara, "EKLE"),
            ("AYRISMAYAN_FINANSMAN_MALIYETI", row.finansman_maliyeti, "CIKAR"),
        ]
    raise KrediAktarimHatasi("Kredi taksit bilesen semantigi kanitla uzlastirilamadi")


def _signed_component_total(values: list[tuple[str, Decimal, str]]) -> Decimal:
    return sum(
        (value if effect == "EKLE" else -value if effect == "CIKAR" else Decimal("0"))
        for _kind, value, effect in values
    )


def _account_currency(source: Session, credit: Kredi) -> str:
    account = source.get(Hesap, credit.hesap_id)
    if account is None:
        raise KrediAktarimHatasi("Kredi kaynak hesabi bulunamadi")
    return account.para_birimi


def legacy_credit_catalog(source: Session) -> list[dict[str, object]]:
    result = []
    for credit in _credits(source):
        installments = list(
            source.scalars(
                select(KrediTaksiti)
                .where(KrediTaksiti.kredi_id == credit.id)
                .order_by(KrediTaksiti.sira_no)
            )
        )
        result.append(
            {
                "urun_kodu": f"LEGACY_HESAP_{credit.hesap_id:04d}",
                "referans_sonu": credit.referans_sonu,
                "kullandirim_tarihi": credit.acilis_tarihi.date(),
                "planlanan_bitis_tarihi": credit.bitis_tarihi.date()
                if credit.bitis_tarihi
                else None,
                "kredi_tutari": credit.kredi_tutari,
                "faiz_orani": credit.faiz_orani,
                "toplam_taksit": credit.toplam_taksit,
                "para_birimi": _account_currency(source, credit),
                "plan_taksit_sayisi": len(installments),
                "plan_toplami": sum((row.taksit_tutari for row in installments), Decimal("0")),
                "bilesen_toplami": sum(
                    (_signed_component_total(_component_values(row)) for row in installments),
                    Decimal("0"),
                ),
            }
        )
    return result


def target_credit_catalog(
    target: Session, contract_uuids: list[uuid_lib.UUID]
) -> list[dict[str, object]]:
    rows = list(
        target.execute(
            select(FinansalUrun, KrediSozlesmesi, KrediOdemePlani)
            .join(KrediSozlesmesi, KrediSozlesmesi.finansal_urun_id == FinansalUrun.id)
            .join(KrediOdemePlani, KrediOdemePlani.kredi_sozlesmesi_id == KrediSozlesmesi.id)
            .where(KrediSozlesmesi.uuid.in_(contract_uuids))
            .order_by(FinansalUrun.urun_kodu)
        )
    )
    result = []
    for product, contract, plan in rows:
        installments = list(
            target.scalars(
                select(KrediPlanTaksiti)
                .where(KrediPlanTaksiti.kredi_odeme_plani_id == plan.id)
                .order_by(KrediPlanTaksiti.sira_no)
            )
        )
        installment_ids = [row.id for row in installments]
        components = list(
            target.scalars(
                select(KrediTaksitiBileseni).where(
                    KrediTaksitiBileseni.kredi_plan_taksiti_id.in_(installment_ids)
                )
            )
        )
        component_total = sum(
            (
                row.planlanan_tutar
                if row.toplama_etkisi == "EKLE"
                else -row.planlanan_tutar
                if row.toplama_etkisi == "CIKAR"
                else Decimal("0")
            )
            for row in components
        )
        result.append(
            {
                "urun_kodu": product.urun_kodu,
                "referans_sonu": contract.sozlesme_referansi,
                "kullandirim_tarihi": contract.kullandirim_tarihi,
                "planlanan_bitis_tarihi": contract.planlanan_bitis_tarihi,
                "kredi_tutari": contract.kredi_tutari,
                "faiz_orani": contract.sozlesme_faiz_orani,
                "toplam_taksit": contract.toplam_taksit_sayisi,
                "para_birimi": contract.para_birimi,
                "plan_taksit_sayisi": len(installments),
                "plan_toplami": sum(
                    (row.planlanan_taksit_tutari for row in installments), Decimal("0")
                ),
                "bilesen_toplami": component_total,
            }
        )
    return result


def verify_credits(
    source: Session, target: Session, scope: KrediAktarimKapsami
) -> KrediAktarimSonucu:
    credits = _credits(source)
    debts = _debts(source, credits)
    _evidence_paths(scope.kanit_koku, {row.kaynak_sha256 for row in credits})
    contract_uuids = [_contract_uuid(row.id) for row in credits]
    contract_ids = list(
        target.scalars(select(KrediSozlesmesi.id).where(KrediSozlesmesi.uuid.in_(contract_uuids)))
    )
    plan_ids = list(
        target.scalars(
            select(KrediOdemePlani.id).where(KrediOdemePlani.kredi_sozlesmesi_id.in_(contract_ids))
        )
    )
    counts = {
        "kredi": len(contract_ids),
        "plan": len(plan_ids),
        "taksit": int(
            target.scalar(
                select(func.count())
                .select_from(KrediPlanTaksiti)
                .where(KrediPlanTaksiti.kredi_odeme_plani_id.in_(plan_ids))
            )
            or 0
        ),
        "bilesen": int(
            target.scalar(
                select(func.count())
                .select_from(KrediTaksitiBileseni)
                .join(
                    KrediPlanTaksiti,
                    KrediPlanTaksiti.id == KrediTaksitiBileseni.kredi_plan_taksiti_id,
                )
                .where(KrediPlanTaksiti.kredi_odeme_plani_id.in_(plan_ids))
            )
            or 0
        ),
        "durum": int(
            target.scalar(
                select(func.count())
                .select_from(KrediDurumGoruntusu)
                .where(KrediDurumGoruntusu.kredi_sozlesmesi_id.in_(contract_ids))
            )
            or 0
        ),
    }
    source_installments = int(source.scalar(select(func.count()).select_from(KrediTaksiti)) or 0)
    source_components = sum(
        len(_component_values(row)) for row in source.scalars(select(KrediTaksiti))
    )
    if counts != {
        "kredi": len(credits),
        "plan": len(credits),
        "taksit": source_installments,
        "bilesen": source_components,
        "durum": len(credits) * 2,
    }:
        raise KrediAktarimHatasi("Kredi hedef satir sayilari uyusmuyor")
    orphan_count = int(
        target.execute(
            text(
                "SELECT (SELECT count(*) FROM kredi_sozlesmesi k LEFT JOIN finansal_urun u "
                "ON u.id=k.finansal_urun_id WHERE u.id IS NULL) + "
                "(SELECT count(*) FROM kredi_odeme_plani p LEFT JOIN kredi_sozlesmesi k "
                "ON k.id=p.kredi_sozlesmesi_id WHERE k.id IS NULL) + "
                "(SELECT count(*) FROM kredi_plan_taksiti t LEFT JOIN kredi_odeme_plani p "
                "ON p.id=t.kredi_odeme_plani_id WHERE p.id IS NULL) + "
                "(SELECT count(*) FROM kredi_taksiti_bileseni b LEFT JOIN kredi_plan_taksiti t "
                "ON t.id=b.kredi_plan_taksiti_id WHERE t.id IS NULL) + "
                "(SELECT count(*) FROM kredi_durum_goruntusu g LEFT JOIN kredi_sozlesmesi k "
                "ON k.id=g.kredi_sozlesmesi_id WHERE k.id IS NULL)"
            )
        ).scalar_one()
    )
    target_installments = list(
        target.scalars(
            select(KrediPlanTaksiti).where(KrediPlanTaksiti.kredi_odeme_plani_id.in_(plan_ids))
        )
    )
    for installment in target_installments:
        component_rows = list(
            target.scalars(
                select(KrediTaksitiBileseni).where(
                    KrediTaksitiBileseni.kredi_plan_taksiti_id == installment.id
                )
            )
        )
        component_total = sum(
            (
                row.planlanan_tutar
                if row.toplama_etkisi == "EKLE"
                else -row.planlanan_tutar
                if row.toplama_etkisi == "CIKAR"
                else Decimal("0")
            )
            for row in component_rows
        )
        if abs(component_total - installment.planlanan_taksit_tutari) > Decimal("0.01"):
            raise KrediAktarimHatasi("Kredi taksit bilesenleri taksit tutariyla uyusmuyor")
    api_equal = legacy_credit_catalog(source) == target_credit_catalog(target, contract_uuids)
    if orphan_count or not api_equal or len(debts) != len(credits):
        raise KrediAktarimHatasi("Kredi mutabakati basarisiz")
    debt_digests: set[str] = set()
    for debt in debts.values():
        source_file = source.get(KaynakDosya, debt.kaynak_dosya_id)
        if source_file is None:
            raise KrediAktarimHatasi("Kredi borc kanit dosyasi bulunamadi")
        debt_digests.add(source_file.sha256)
    source_file_count = int(
        target.scalar(
            select(func.count())
            .select_from(KaynakDosya)
            .where(KaynakDosya.sha256.in_({row.kaynak_sha256 for row in credits} | debt_digests))
        )
        or 0
    )
    return KrediAktarimSonucu(
        kredi_sayisi=counts["kredi"],
        plan_sayisi=counts["plan"],
        taksit_sayisi=counts["taksit"],
        bilesen_sayisi=counts["bilesen"],
        durum_sayisi=counts["durum"],
        kaynak_dosya_sayisi=source_file_count,
        yetim_fk_sayisi=orphan_count,
        uuid_set_hashleri={"kredi_sozlesmesi": _uuid_hash(contract_uuids)},
        api_mutabakati=api_equal,
        canonical_islem_degismedi=True,
    )


def transfer_credits(
    source: Session,
    target: Session,
    scope: KrediAktarimKapsami,
    *,
    fail_after: int | None = None,
) -> KrediAktarimSonucu:
    credits = _credits(source)
    debts = _debts(source, credits)
    evidence_paths = _evidence_paths(scope.kanit_koku, {row.kaynak_sha256 for row in credits})
    source_file_uuids = {
        row.sha256: row.uuid
        for row in source.scalars(
            select(KaynakDosya).where(
                KaynakDosya.sha256.in_({credit.kaynak_sha256 for credit in credits})
            )
        )
    }
    creator_id = _migration_user_id(target)
    canonical_before = int(source.scalar(select(func.count()).select_from(Islem)) or 0)
    inserted = {
        "kaynak_dosya": 0,
        "kredi_sozlesmesi": 0,
        "kredi_odeme_plani": 0,
        "kredi_plan_taksiti": 0,
        "kredi_taksiti_bileseni": 0,
        "kredi_durum_goruntusu": 0,
    }

    def checkpoint() -> None:
        if fail_after is not None and sum(inserted.values()) >= fail_after:
            raise KrediAktarimHatasi("Kredi hata enjeksiyonunda durduruldu")

    for source_credit in credits:
        currency = _account_currency(source, source_credit)
        product = target.scalar(
            select(FinansalUrun).where(
                FinansalUrun.urun_kodu == f"LEGACY_HESAP_{source_credit.hesap_id:04d}",
                FinansalUrun.urun_turu == "KREDI",
            )
        )
        if product is None:
            raise KrediAktarimHatasi("Kredi ortak finansal urunu bulunamadi")
        plan_file, added = _source_file_from_path(
            target,
            source_credit.kaynak_sha256,
            evidence_paths[source_credit.kaynak_sha256],
            scope.kanit_koku,
            "KREDI_ODEME_PLANI",
            source_file_uuids.get(source_credit.kaynak_sha256),
        )
        inserted["kaynak_dosya"] += int(added)
        checkpoint()
        debt = debts[source_credit.id]
        source_debt_file = source.get(KaynakDosya, debt.kaynak_dosya_id)
        if source_debt_file is None:
            raise KrediAktarimHatasi("Kredi borc kanit dosyasi bulunamadi")
        debt_file, added = _source_file_from_row(target, source_debt_file)
        inserted["kaynak_dosya"] += int(added)
        checkpoint()
        contract_uuid = _contract_uuid(source_credit.id)
        contract = target.scalar(
            select(KrediSozlesmesi).where(KrediSozlesmesi.uuid == contract_uuid)
        )
        if contract is None:
            contract = KrediSozlesmesi(
                finansal_urun_id=product.id,
                bagli_odeme_banka_hesabi_id=None,
                kredi_turu="DIGER",
                sozlesme_referansi=source_credit.referans_sonu,
                durum="AKTIF" if source_credit.aktif else "KAPALI",
                kullandirim_tarihi=source_credit.acilis_tarihi.date(),
                planlanan_bitis_tarihi=source_credit.bitis_tarihi.date()
                if source_credit.bitis_tarihi
                else None,
                gercek_kapanis_tarihi=None,
                kapanis_turu=None,
                kapanis_nedeni=None,
                kredi_tutari=source_credit.kredi_tutari,
                sozlesme_faiz_orani=source_credit.faiz_orani,
                toplam_taksit_sayisi=source_credit.toplam_taksit,
                para_birimi=currency,
                uuid=contract_uuid,
                olusturan_kullanici_id=creator_id,
                versiyon_no=1,
            )
            target.add(contract)
            target.flush()
            inserted["kredi_sozlesmesi"] += 1
            checkpoint()
        plan_uuid = _plan_uuid(source_credit.id, source_credit.kaynak_sha256)
        plan = target.scalar(select(KrediOdemePlani).where(KrediOdemePlani.uuid == plan_uuid))
        if plan is None:
            plan = KrediOdemePlani(
                kredi_sozlesmesi_id=contract.id,
                yerine_gectigi_plan_id=None,
                kaynak_dosya_id=plan_file.id,
                revizyon_no=1,
                gecerlilik_baslangic_tarihi=source_credit.acilis_tarihi.date(),
                gecerlilik_bitis_tarihi=None,
                plan_nedeni="ILK_PLAN",
                durum="GECERLI",
                uuid=plan_uuid,
                olusturan_kullanici_id=creator_id,
                versiyon_no=1,
            )
            target.add(plan)
            target.flush()
            inserted["kredi_odeme_plani"] += 1
            checkpoint()
        source_installments = list(
            source.scalars(
                select(KrediTaksiti)
                .where(KrediTaksiti.kredi_id == source_credit.id)
                .order_by(KrediTaksiti.sira_no)
            )
        )
        for source_installment in source_installments:
            installment_uuid = _installment_uuid(plan_uuid, source_installment.sira_no)
            installment = target.scalar(
                select(KrediPlanTaksiti).where(KrediPlanTaksiti.uuid == installment_uuid)
            )
            if installment is None:
                installment = KrediPlanTaksiti(
                    kredi_odeme_plani_id=plan.id,
                    kaynak_kayit_id=None,
                    sira_no=source_installment.sira_no,
                    vade_tarihi=source_installment.taksit_tarihi.date(),
                    planlanan_taksit_tutari=source_installment.taksit_tutari,
                    plan_sonrasi_kalan_anapara=source_installment.kalan_anapara,
                    para_birimi=currency,
                    istisna_durumu=None,
                    uuid=installment_uuid,
                    olusturan_kullanici_id=creator_id,
                )
                target.add(installment)
                target.flush()
                inserted["kredi_plan_taksiti"] += 1
                checkpoint()
            for component_type, value, effect in _component_values(source_installment):
                component_uuid = _component_uuid(installment_uuid, component_type)
                if (
                    target.scalar(
                        select(KrediTaksitiBileseni).where(
                            KrediTaksitiBileseni.uuid == component_uuid
                        )
                    )
                    is None
                ):
                    target.add(
                        KrediTaksitiBileseni(
                            kredi_plan_taksiti_id=installment.id,
                            kaynak_kayit_id=None,
                            bilesen_turu=component_type,
                            planlanan_tutar=value,
                            toplama_etkisi=effect,
                            para_birimi=currency,
                            uuid=component_uuid,
                            olusturan_kullanici_id=creator_id,
                        )
                    )
                    inserted["kredi_taksiti_bileseni"] += 1
                    checkpoint()
        plan_snapshot_uuid = _snapshot_uuid(contract_uuid, source_credit.kaynak_sha256)
        if (
            target.scalar(
                select(KrediDurumGoruntusu).where(KrediDurumGoruntusu.uuid == plan_snapshot_uuid)
            )
            is None
        ):
            target.add(
                KrediDurumGoruntusu(
                    kredi_sozlesmesi_id=contract.id,
                    kaynak_dosya_id=plan_file.id,
                    durum_zamani=source_credit.olusturulma_zamani,
                    kalan_anapara=None,
                    kalan_toplam_borc=source_credit.kalan_toplam_borc,
                    kapama_tutari=source_credit.kapama_tutari,
                    odenen_taksit_sayisi=source_credit.odenen_taksit,
                    kalan_taksit_sayisi=(source_credit.toplam_taksit - source_credit.odenen_taksit),
                    blokeli_tutar=source_credit.blokeli_tutar,
                    bloke_cozulme_tarihi=source_credit.bloke_cozulme_tarihi.date()
                    if source_credit.bloke_cozulme_tarihi
                    else None,
                    sonraki_taksit_tarihi=source_credit.sonraki_taksit_tarihi.date()
                    if source_credit.sonraki_taksit_tarihi
                    else None,
                    sonraki_taksit_tutari=source_credit.taksit_tutari,
                    para_birimi=currency,
                    kaynak_sistemi="LEGACY_KREDI",
                    aciklama=None,
                    uuid=plan_snapshot_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["kredi_durum_goruntusu"] += 1
            checkpoint()
        debt_snapshot_uuid = _snapshot_uuid(contract_uuid, source_debt_file.sha256)
        if (
            target.scalar(
                select(KrediDurumGoruntusu).where(KrediDurumGoruntusu.uuid == debt_snapshot_uuid)
            )
            is None
        ):
            target.add(
                KrediDurumGoruntusu(
                    kredi_sozlesmesi_id=contract.id,
                    kaynak_dosya_id=debt_file.id,
                    durum_zamani=debt.durum_tarihi,
                    kalan_anapara=None,
                    kalan_toplam_borc=debt.tutar,
                    kapama_tutari=None,
                    odenen_taksit_sayisi=None,
                    kalan_taksit_sayisi=None,
                    blokeli_tutar=None,
                    bloke_cozulme_tarihi=None,
                    sonraki_taksit_tarihi=None,
                    sonraki_taksit_tutari=None,
                    para_birimi=debt.para_birimi,
                    kaynak_sistemi="LEGACY_BORC_KALEMI",
                    aciklama=None,
                    uuid=debt_snapshot_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["kredi_durum_goruntusu"] += 1
            checkpoint()
    target.flush()
    result = verify_credits(source, target, scope)
    result.eklenen = inserted
    result.canonical_islem_degismedi = canonical_before == int(
        source.scalar(select(func.count()).select_from(Islem)) or 0
    )
    if not result.canonical_islem_degismedi:
        raise KrediAktarimHatasi("Canonical hareketler degisti")
    return result
