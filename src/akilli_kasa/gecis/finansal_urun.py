from __future__ import annotations

import hashlib
import re
import uuid as uuid_lib
from dataclasses import dataclass, field

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import GORUNMEYEN_HESAPLAR, finansal_urun_katalogu
from akilli_kasa.domain.models import Hesap, Islem, IslemKaynagi, KaynakKayit, Kredi
from akilli_kasa.finansal_urun.models import (
    FinansalUrun,
    FinansalUrunReferansi,
    FinansalUrunSahibi,
)
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kurum.models import Kurum

URUN_UUID_NAMESPACE = uuid_lib.UUID("46cb11ed-9960-4bf2-bc9b-60ce377c72b7")
SAHIP_UUID_NAMESPACE = uuid_lib.UUID("19656e03-5c58-4e70-8e08-085608b71ce8")
REFERANS_UUID_NAMESPACE = uuid_lib.UUID("5ed974c7-1704-48ba-bd78-a13f06309ca1")
TUR_ESLEMESI = {
    "banka": "BANKA_HESABI",
    "kredi_karti": "KART_HESABI",
    "kredi": "KREDI",
}


class FinansalUrunAktarimHatasi(RuntimeError):
    """Finansal urun aktarim kapsam veya mutabakat ihlalini bildirir."""


@dataclass(frozen=True)
class FinansalUrunEslemesi:
    kisi_uuid: uuid_lib.UUID
    hesap_kurum_uuidleri: dict[int, uuid_lib.UUID]


@dataclass
class FinansalUrunAktarimSonucu:
    eklenen: dict[str, int] = field(default_factory=dict)
    kaynak_sayisi: int = 0
    hedef_sayisi: int = 0
    gecis_hesabi_sayisi: int = 0
    yetim_fk_sayisi: int = 0
    eksik_detay_sayisi: int = 0
    tam_referans_sayisi: int = 0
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
        raise FinansalUrunAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(value)


def _scope(source: Session, target: Session, mapping: FinansalUrunEslemesi):
    accounts = list(
        source.scalars(
            select(Hesap)
            .where(Hesap.tur != "gecis", Hesap.ad.not_in(GORUNMEYEN_HESAPLAR))
            .order_by(Hesap.id)
        )
    )
    account_ids = {row.id for row in accounts}
    if account_ids != set(mapping.hesap_kurum_uuidleri):
        raise FinansalUrunAktarimHatasi("Finansal urun esleme kapsami kaynakla uyusmuyor")
    person = target.scalar(select(Kisi).where(Kisi.uuid == mapping.kisi_uuid))
    institutions = list(
        target.scalars(
            select(Kurum).where(Kurum.uuid.in_(set(mapping.hesap_kurum_uuidleri.values())))
        )
    )
    institution_by_uuid = {row.uuid: row for row in institutions}
    if person is None or set(institution_by_uuid) != set(mapping.hesap_kurum_uuidleri.values()):
        raise FinansalUrunAktarimHatasi("Eslenen kisi veya banka hedefte bulunamadi")
    if any(row.kurum_turu != "BANKA" for row in institutions):
        raise FinansalUrunAktarimHatasi("Finansal urun yalniz banka kurumuna baglanabilir")
    return accounts, person, institution_by_uuid


def _product_uuid(account_id: int) -> uuid_lib.UUID:
    return uuid_lib.uuid5(URUN_UUID_NAMESPACE, f"hesap:{account_id}")


def _references(source: Session, account: Hesap) -> list[tuple[str, str, str]]:
    credit = source.scalar(select(Kredi).where(Kredi.hesap_id == account.id))
    text_values = [account.ad, account.aciklama]
    if credit is not None:
        text_values.append(credit.referans_sonu)
    suffixes = {
        match
        for value in text_values
        if value
        for match in re.findall(r"(?<!\d)(\d{4})(?!\d)", value)
    }
    reference_type = {
        "banka": "HESAP_SONU",
        "kredi_karti": "KART_SONU",
        "kredi": "KREDI_SONU",
    }.get(account.tur)
    if reference_type is None:
        raise FinansalUrunAktarimHatasi("Finansal urun turu maskeli referansa uygun degil")
    references = {(reference_type, suffix, "LEGACY_HESAP") for suffix in sorted(suffixes)}
    linked_values = source.scalars(
        select(KaynakKayit.kaynak_hesap_referansi)
        .join(IslemKaynagi, IslemKaynagi.kaynak_kayit_id == KaynakKayit.id)
        .join(Islem, Islem.id == IslemKaynagi.islem_id)
        .where(
            KaynakKayit.kaynak_hesap_referansi.is_not(None),
            (Islem.kaynak_hesap_id == account.id) | (Islem.hedef_hesap_id == account.id),
        )
    )
    for value in linked_values:
        digits = re.sub(r"\D", "", value or "")
        if len(digits) >= 4:
            references.add(("DIGER_MASKELI", digits[-4:], "KAYNAK_KAYIT"))
    if not references:
        raise FinansalUrunAktarimHatasi("Finansal urun maskeli referansi eksik")
    return sorted(references)


def legacy_financial_product_catalog(source: Session) -> list[dict[str, object]]:
    return finansal_urun_katalogu(source)


def target_financial_product_catalog(
    target: Session, product_uuids: list[uuid_lib.UUID]
) -> list[dict[str, object]]:
    return sorted(
        [
            {"ad": row.ad, "tur": row.urun_turu, "para_birimi": row.para_birimi, "durum": row.durum}
            for row in target.scalars(
                select(FinansalUrun).where(FinansalUrun.uuid.in_(product_uuids))
            )
        ],
        key=lambda item: (str(item["ad"]).casefold(), str(item["tur"])),
    )


def verify_financial_products(
    source: Session, target: Session, mapping: FinansalUrunEslemesi
) -> FinansalUrunAktarimSonucu:
    accounts, person, _institutions = _scope(source, target, mapping)
    expected = [_product_uuid(row.id) for row in accounts]
    products = list(target.scalars(select(FinansalUrun).where(FinansalUrun.uuid.in_(expected))))
    product_ids = [row.id for row in products]
    owner_count = int(
        target.scalar(
            select(func.count())
            .select_from(FinansalUrunSahibi)
            .where(
                FinansalUrunSahibi.finansal_urun_id.in_(product_ids),
                FinansalUrunSahibi.kisi_id == person.id,
            )
        )
        or 0
    )
    reference_count = int(
        target.scalar(
            select(func.count())
            .select_from(FinansalUrunReferansi)
            .where(FinansalUrunReferansi.finansal_urun_id.in_(product_ids))
        )
        or 0
    )
    expected_reference_count = sum(len(_references(source, row)) for row in accounts)
    if (
        len(products) != len(accounts)
        or owner_count != len(accounts)
        or reference_count != expected_reference_count
    ):
        raise FinansalUrunAktarimHatasi("Finansal urun hedef satir sayilari uyusmuyor")
    orphan_count = int(
        target.execute(
            text(
                "SELECT count(*) FROM finansal_urun u "
                "LEFT JOIN kurum k ON k.id=u.kurum_id "
                "LEFT JOIN finansal_urun_sahibi s ON s.finansal_urun_id=u.id "
                "LEFT JOIN kisi p ON p.id=s.kisi_id "
                "WHERE k.id IS NULL OR s.id IS NULL OR p.id IS NULL"
            )
        ).scalar_one()
    )
    full_reference_count = int(
        target.execute(
            text("SELECT count(*) FROM finansal_urun_referansi WHERE length(referans_sonu) <> 4")
        ).scalar_one()
    )
    api_equal = legacy_financial_product_catalog(source) == target_financial_product_catalog(
        target, expected
    )
    if orphan_count or full_reference_count or not api_equal:
        raise FinansalUrunAktarimHatasi("Finansal urun mutabakati basarisiz")
    return FinansalUrunAktarimSonucu(
        kaynak_sayisi=len(accounts),
        hedef_sayisi=len(products),
        gecis_hesabi_sayisi=int(
            source.scalar(select(func.count()).select_from(Hesap).where(Hesap.tur == "gecis")) or 0
        ),
        yetim_fk_sayisi=orphan_count,
        eksik_detay_sayisi=len(products),
        tam_referans_sayisi=full_reference_count,
        uuid_set_hashleri={"finansal_urun": _uuid_hash(expected)},
        api_mutabakati=api_equal,
        canonical_islem_degismedi=True,
    )


def transfer_financial_products(
    source: Session,
    target: Session,
    mapping: FinansalUrunEslemesi,
    *,
    fail_after: int | None = None,
) -> FinansalUrunAktarimSonucu:
    accounts, person, institutions = _scope(source, target, mapping)
    creator_id = _migration_user_id(target)
    canonical_before = int(source.scalar(select(func.count()).select_from(Islem)) or 0)
    inserted = {"finansal_urun": 0, "finansal_urun_sahibi": 0, "finansal_urun_referansi": 0}
    for account in accounts:
        product_uuid = _product_uuid(account.id)
        product = target.scalar(select(FinansalUrun).where(FinansalUrun.uuid == product_uuid))
        credit = source.scalar(select(Kredi).where(Kredi.hesap_id == account.id))
        if product is None:
            product = FinansalUrun(
                kurum_id=institutions[mapping.hesap_kurum_uuidleri[account.id]].id,
                kurum_birimi_id=None,
                ust_finansal_urun_id=None,
                urun_kodu=f"LEGACY_HESAP_{account.id:04d}",
                urun_turu=TUR_ESLEMESI[account.tur],
                durum="AKTIF" if account.aktif else "KAPALI",
                detay_durumu="BEKLIYOR",
                acilis_tarihi=credit.acilis_tarihi.date() if credit else None,
                kapanis_tarihi=None,
                para_birimi=account.para_birimi,
                ad=account.ad,
                aciklama=account.aciklama,
                uuid=product_uuid,
                olusturan_kullanici_id=creator_id,
                versiyon_no=1,
            )
            target.add(product)
            target.flush()
            inserted["finansal_urun"] += 1
        elif product.aciklama != account.aciklama:
            product.aciklama = account.aciklama
        owner_uuid = uuid_lib.uuid5(SAHIP_UUID_NAMESPACE, f"{product_uuid}:{person.uuid}:SAHIP")
        if (
            target.scalar(select(FinansalUrunSahibi).where(FinansalUrunSahibi.uuid == owner_uuid))
            is None
        ):
            target.add(
                FinansalUrunSahibi(
                    finansal_urun_id=product.id,
                    kisi_id=person.id,
                    sahiplik_rolu="SAHIP",
                    gecerlilik_baslangic_tarihi=None,
                    gecerlilik_bitis_tarihi=None,
                    birincil_mi=True,
                    uuid=owner_uuid,
                    olusturan_kullanici_id=creator_id,
                    versiyon_no=1,
                )
            )
            inserted["finansal_urun_sahibi"] += 1
        for ref_type, suffix, source_system in _references(source, account):
            ref_uuid = uuid_lib.uuid5(
                REFERANS_UUID_NAMESPACE, f"{product_uuid}:{ref_type}:{suffix}:{source_system}"
            )
            if (
                target.scalar(
                    select(FinansalUrunReferansi).where(FinansalUrunReferansi.uuid == ref_uuid)
                )
                is None
            ):
                target.add(
                    FinansalUrunReferansi(
                        finansal_urun_id=product.id,
                        referans_turu=ref_type,
                        referans_sonu=suffix,
                        kaynak_sistemi=source_system,
                        gecerlilik_baslangic_tarihi=None,
                        gecerlilik_bitis_tarihi=None,
                        uuid=ref_uuid,
                        olusturan_kullanici_id=creator_id,
                    )
                )
                inserted["finansal_urun_referansi"] += 1
        target.flush()
        if fail_after is not None and sum(inserted.values()) >= fail_after:
            raise FinansalUrunAktarimHatasi("Finansal urun hata enjeksiyonunda durduruldu")
    result = verify_financial_products(source, target, mapping)
    result.eklenen = inserted
    result.canonical_islem_degismedi = canonical_before == int(
        source.scalar(select(func.count()).select_from(Islem)) or 0
    )
    if not result.canonical_islem_degismedi:
        raise FinansalUrunAktarimHatasi("Canonical hareketler degisti")
    return result
