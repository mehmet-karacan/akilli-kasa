from __future__ import annotations

import hashlib
import uuid as uuid_lib
from dataclasses import dataclass, field

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import GORUNMEYEN_HESAPLAR
from akilli_kasa.banka_kart.models import (
    BankaHesabi,
    EkHesap,
    EkHesapDurumGoruntusu,
    Kart,
    KartDurumGoruntusu,
    KartHesabi,
)
from akilli_kasa.domain.models import BorcKalemi, Hesap, Islem
from akilli_kasa.finansal_urun.models import (
    FinansalUrun,
    FinansalUrunReferansi,
    FinansalUrunSahibi,
)
from akilli_kasa.gecis.finansal_urun import (
    REFERANS_UUID_NAMESPACE,
    SAHIP_UUID_NAMESPACE,
    URUN_UUID_NAMESPACE,
)
from akilli_kasa.kimlik.models import Kisi, Kullanici

BANKA_HESABI_UUID_NAMESPACE = uuid_lib.UUID("8b9f6870-f89a-49e7-a1e6-ec409f08e380")
EK_HESAP_UUID_NAMESPACE = uuid_lib.UUID("a17737a1-f0c1-4821-9472-cce39b2c0867")
EK_HESAP_DURUM_UUID_NAMESPACE = uuid_lib.UUID("702c4f35-f360-4eb5-8111-2965c244745f")
KART_HESABI_UUID_NAMESPACE = uuid_lib.UUID("cb0f06ca-55c4-48c7-8a74-a5cc57445c51")
KART_UUID_NAMESPACE = uuid_lib.UUID("d90c7836-690c-40a1-9a48-dad57a9e9216")
KART_DURUM_UUID_NAMESPACE = uuid_lib.UUID("84ed32e9-ab8b-486d-93db-4b96ed5591a6")


class BankaKartAktarimHatasi(RuntimeError):
    """Banka ve kart aktarim kapsam ya da mutabakat ihlalini bildirir."""


@dataclass(frozen=True)
class BankaHesabiReferansi:
    hesap_numarasi_sonu: str | None
    iban_sonu: str | None


@dataclass(frozen=True)
class BankaKartEslemesi:
    kisi_uuid: uuid_lib.UUID
    banka_hesap_referanslari: dict[int, BankaHesabiReferansi]
    kart_sonlari: dict[int, str]
    ek_hesap_bagli_hesap_id: int


@dataclass
class BankaKartAktarimSonucu:
    eklenen: dict[str, int] = field(default_factory=dict)
    banka_hesabi_sayisi: int = 0
    kart_hesabi_sayisi: int = 0
    kart_sayisi: int = 0
    kart_durum_sayisi: int = 0
    ek_hesap_sayisi: int = 0
    ek_hesap_durum_sayisi: int = 0
    dislanan_placeholder_sayisi: int = 0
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
        raise BankaKartAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(value)


def _valid_suffix(value: str | None) -> bool:
    return value is None or (len(value) == 4 and value.isascii() and value.isdigit())


def _scope(source: Session, target: Session, mapping: BankaKartEslemesi):
    bank_accounts = list(
        source.scalars(
            select(Hesap)
            .where(Hesap.tur == "banka", Hesap.ad.not_in(GORUNMEYEN_HESAPLAR))
            .order_by(Hesap.id)
        )
    )
    card_accounts = list(
        source.scalars(
            select(Hesap)
            .where(Hesap.tur == "kredi_karti", Hesap.ad.not_in(GORUNMEYEN_HESAPLAR))
            .order_by(Hesap.id)
        )
    )
    if {row.id for row in bank_accounts} != set(mapping.banka_hesap_referanslari):
        raise BankaKartAktarimHatasi("Banka hesabi esleme kapsami kaynakla uyusmuyor")
    if {row.id for row in card_accounts} != set(mapping.kart_sonlari):
        raise BankaKartAktarimHatasi("Kart hesabi esleme kapsami kaynakla uyusmuyor")
    if mapping.ek_hesap_bagli_hesap_id not in mapping.banka_hesap_referanslari:
        raise BankaKartAktarimHatasi("Ek hesap bagli banka hesabi kapsam disinda")
    suffixes = [
        value
        for ref in mapping.banka_hesap_referanslari.values()
        for value in (ref.hesap_numarasi_sonu, ref.iban_sonu)
    ] + list(mapping.kart_sonlari.values())
    if any(not _valid_suffix(value) for value in suffixes):
        raise BankaKartAktarimHatasi("Esleme yalniz dort haneli maskeli referans icerebilir")
    person = target.scalar(select(Kisi).where(Kisi.uuid == mapping.kisi_uuid))
    if person is None:
        raise BankaKartAktarimHatasi("Kart hamili kisi hedefte bulunamadi")
    products = list(
        target.scalars(
            select(FinansalUrun).where(
                FinansalUrun.urun_kodu.in_(
                    [f"LEGACY_HESAP_{row.id:04d}" for row in bank_accounts + card_accounts]
                )
            )
        )
    )
    product_by_code = {row.urun_kodu: row for row in products}
    if len(product_by_code) != len(bank_accounts) + len(card_accounts):
        raise BankaKartAktarimHatasi("Ortak finansal urun kayitlari eksik")
    return bank_accounts, card_accounts, person, product_by_code


def _bank_uuid(account_id: int) -> uuid_lib.UUID:
    return uuid_lib.uuid5(BANKA_HESABI_UUID_NAMESPACE, f"hesap:{account_id}")


def _card_account_uuid(account_id: int) -> uuid_lib.UUID:
    return uuid_lib.uuid5(KART_HESABI_UUID_NAMESPACE, f"hesap:{account_id}")


def _card_uuid(account_id: int, suffix: str) -> uuid_lib.UUID:
    return uuid_lib.uuid5(KART_UUID_NAMESPACE, f"hesap:{account_id}:kart:{suffix}")


def _card_snapshot_uuid(account: Hesap) -> uuid_lib.UUID:
    return uuid_lib.uuid5(
        KART_DURUM_UUID_NAMESPACE, f"hesap:{account.id}:{account.olusturulma_zamani.isoformat()}"
    )


def _overdraft_uuid(debt_id: int) -> uuid_lib.UUID:
    return uuid_lib.uuid5(URUN_UUID_NAMESPACE, f"borc:{debt_id}:ek-hesap")


def _overdraft_detail_uuid(debt_id: int) -> uuid_lib.UUID:
    return uuid_lib.uuid5(EK_HESAP_UUID_NAMESPACE, f"borc:{debt_id}")


def _overdraft_snapshot_uuid(debt: BorcKalemi) -> uuid_lib.UUID:
    return uuid_lib.uuid5(
        EK_HESAP_DURUM_UUID_NAMESPACE, f"borc:{debt.id}:{debt.durum_tarihi.isoformat()}"
    )


def _overdraft(source: Session) -> BorcKalemi:
    rows = list(
        source.scalars(
            select(BorcKalemi)
            .where(BorcKalemi.tur == "EK_HESAP", BorcKalemi.aktif.is_(True))
            .order_by(BorcKalemi.id)
        )
    )
    if len(rows) != 1:
        raise BankaKartAktarimHatasi("Tek aktif ve kaynakli ek hesap borcu bekleniyor")
    return rows[0]


def legacy_bank_card_catalog(source: Session, mapping: BankaKartEslemesi) -> dict[str, object]:
    bank_accounts, card_accounts, _person, _products = _scope_without_target(source, mapping)
    debt = _overdraft(source)
    return {
        "banka_hesaplari": [
            {
                "ad": row.ad,
                "durum": "AKTIF" if row.aktif else "KAPALI",
                "para_birimi": row.para_birimi,
                "hesap_sonu": mapping.banka_hesap_referanslari[row.id].hesap_numarasi_sonu,
                "iban_sonu": mapping.banka_hesap_referanslari[row.id].iban_sonu,
            }
            for row in bank_accounts
        ],
        "kart_hesaplari": [
            {
                "ad": row.ad,
                "durum": "AKTIF" if row.aktif else "KAPALI",
                "para_birimi": row.para_birimi,
                "kart_sonu": mapping.kart_sonlari[row.id],
                "limit": row.limit_tutari,
            }
            for row in card_accounts
        ],
        "ek_hesap": {
            "durum": "AKTIF" if debt.aktif else "KAPALI",
            "para_birimi": debt.para_birimi,
            "kullanilan_borc": debt.tutar,
        },
    }


def _scope_without_target(source: Session, mapping: BankaKartEslemesi):
    bank_accounts = list(
        source.scalars(
            select(Hesap)
            .where(Hesap.tur == "banka", Hesap.ad.not_in(GORUNMEYEN_HESAPLAR))
            .order_by(Hesap.id)
        )
    )
    card_accounts = list(
        source.scalars(
            select(Hesap)
            .where(Hesap.tur == "kredi_karti", Hesap.ad.not_in(GORUNMEYEN_HESAPLAR))
            .order_by(Hesap.id)
        )
    )
    if {row.id for row in bank_accounts} != set(mapping.banka_hesap_referanslari):
        raise BankaKartAktarimHatasi("Banka hesabi esleme kapsami kaynakla uyusmuyor")
    if {row.id for row in card_accounts} != set(mapping.kart_sonlari):
        raise BankaKartAktarimHatasi("Kart hesabi esleme kapsami kaynakla uyusmuyor")
    return bank_accounts, card_accounts, None, None


def target_bank_card_catalog(target: Session) -> dict[str, object]:
    banks = list(
        target.execute(
            select(FinansalUrun, BankaHesabi)
            .join(BankaHesabi, BankaHesabi.finansal_urun_id == FinansalUrun.id)
            .order_by(FinansalUrun.urun_kodu)
        )
    )
    cards = list(
        target.execute(
            select(FinansalUrun, KartHesabi, Kart)
            .join(KartHesabi, KartHesabi.finansal_urun_id == FinansalUrun.id)
            .join(Kart, Kart.kart_hesabi_id == KartHesabi.id)
            .order_by(FinansalUrun.urun_kodu)
        )
    )
    latest_limits = {
        row.kart_hesabi_id: row.kart_limiti for row in target.scalars(select(KartDurumGoruntusu))
    }
    overdraft = target.execute(
        select(FinansalUrun, EkHesap, EkHesapDurumGoruntusu)
        .join(EkHesap, EkHesap.finansal_urun_id == FinansalUrun.id)
        .join(EkHesapDurumGoruntusu, EkHesapDurumGoruntusu.ek_hesap_id == EkHesap.id)
    ).one()
    return {
        "banka_hesaplari": [
            {
                "ad": product.ad,
                "durum": product.durum,
                "para_birimi": product.para_birimi,
                "hesap_sonu": detail.hesap_numarasi_sonu,
                "iban_sonu": detail.iban_sonu,
            }
            for product, detail in banks
        ],
        "kart_hesaplari": [
            {
                "ad": product.ad,
                "durum": product.durum,
                "para_birimi": product.para_birimi,
                "kart_sonu": card.kart_sonu,
                "limit": latest_limits.get(detail.id),
            }
            for product, detail, card in cards
        ],
        "ek_hesap": {
            "durum": overdraft[1].durum,
            "para_birimi": overdraft[2].para_birimi,
            "kullanilan_borc": overdraft[2].kullanilan_borc,
        },
    }


def verify_bank_cards(
    source: Session, target: Session, mapping: BankaKartEslemesi
) -> BankaKartAktarimSonucu:
    bank_accounts, card_accounts, _person, _products = _scope(source, target, mapping)
    bank_uuids = [_bank_uuid(row.id) for row in bank_accounts]
    card_account_uuids = [_card_account_uuid(row.id) for row in card_accounts]
    card_uuids = [_card_uuid(row.id, mapping.kart_sonlari[row.id]) for row in card_accounts]
    debt = _overdraft(source)
    counts = {
        "banka": int(
            target.scalar(
                select(func.count())
                .select_from(BankaHesabi)
                .where(BankaHesabi.uuid.in_(bank_uuids))
            )
            or 0
        ),
        "kart_hesabi": int(
            target.scalar(
                select(func.count())
                .select_from(KartHesabi)
                .where(KartHesabi.uuid.in_(card_account_uuids))
            )
            or 0
        ),
        "kart": int(
            target.scalar(select(func.count()).select_from(Kart).where(Kart.uuid.in_(card_uuids)))
            or 0
        ),
        "kart_durum": int(target.scalar(select(func.count()).select_from(KartDurumGoruntusu)) or 0),
        "ek_hesap": int(
            target.scalar(
                select(func.count())
                .select_from(EkHesap)
                .where(EkHesap.uuid == _overdraft_detail_uuid(debt.id))
            )
            or 0
        ),
        "ek_hesap_durum": int(
            target.scalar(
                select(func.count())
                .select_from(EkHesapDurumGoruntusu)
                .where(EkHesapDurumGoruntusu.uuid == _overdraft_snapshot_uuid(debt))
            )
            or 0
        ),
    }
    expected_limits = sum(row.limit_tutari is not None for row in card_accounts)
    if counts != {
        "banka": len(bank_accounts),
        "kart_hesabi": len(card_accounts),
        "kart": len(card_accounts),
        "kart_durum": expected_limits,
        "ek_hesap": 1,
        "ek_hesap_durum": 1,
    }:
        raise BankaKartAktarimHatasi("Banka ve kart hedef satir sayilari uyusmuyor")
    orphan_count = int(
        target.execute(
            text(
                "SELECT (SELECT count(*) FROM banka_hesabi b LEFT JOIN finansal_urun u "
                "ON u.id=b.finansal_urun_id WHERE u.id IS NULL) + "
                "(SELECT count(*) FROM kart_hesabi h LEFT JOIN finansal_urun u "
                "ON u.id=h.finansal_urun_id WHERE u.id IS NULL) + "
                "(SELECT count(*) FROM kart k LEFT JOIN kart_hesabi h "
                "ON h.id=k.kart_hesabi_id WHERE h.id IS NULL) + "
                "(SELECT count(*) FROM ek_hesap e LEFT JOIN banka_hesabi b "
                "ON b.id=e.bagli_banka_hesabi_id WHERE b.id IS NULL)"
            )
        ).scalar_one()
    )
    api_equal = legacy_bank_card_catalog(source, mapping) == target_bank_card_catalog(target)
    if orphan_count or not api_equal:
        raise BankaKartAktarimHatasi("Banka ve kart mutabakati basarisiz")
    hidden_count = int(
        source.scalar(
            select(func.count()).select_from(Hesap).where(Hesap.ad.in_(GORUNMEYEN_HESAPLAR))
        )
        or 0
    )
    return BankaKartAktarimSonucu(
        banka_hesabi_sayisi=counts["banka"],
        kart_hesabi_sayisi=counts["kart_hesabi"],
        kart_sayisi=counts["kart"],
        kart_durum_sayisi=counts["kart_durum"],
        ek_hesap_sayisi=counts["ek_hesap"],
        ek_hesap_durum_sayisi=counts["ek_hesap_durum"],
        dislanan_placeholder_sayisi=hidden_count,
        yetim_fk_sayisi=orphan_count,
        uuid_set_hashleri={
            "banka_hesabi": _uuid_hash(bank_uuids),
            "kart_hesabi": _uuid_hash(card_account_uuids),
            "kart": _uuid_hash(card_uuids),
            "ek_hesap": _uuid_hash([_overdraft_detail_uuid(debt.id)]),
        },
        api_mutabakati=api_equal,
        canonical_islem_degismedi=True,
    )


def transfer_bank_cards(
    source: Session,
    target: Session,
    mapping: BankaKartEslemesi,
    *,
    fail_after: int | None = None,
) -> BankaKartAktarimSonucu:
    bank_accounts, card_accounts, person, products = _scope(source, target, mapping)
    creator_id = _migration_user_id(target)
    canonical_before = int(source.scalar(select(func.count()).select_from(Islem)) or 0)
    inserted = {
        "banka_hesabi": 0,
        "kart_hesabi": 0,
        "kart": 0,
        "kart_durum_goruntusu": 0,
        "ek_hesap_urun": 0,
        "ek_hesap_sahibi": 0,
        "ek_hesap_referansi": 0,
        "ek_hesap": 0,
        "ek_hesap_durum_goruntusu": 0,
    }

    def checkpoint() -> None:
        if fail_after is not None and sum(inserted.values()) >= fail_after:
            raise BankaKartAktarimHatasi("Banka kart hata enjeksiyonunda durduruldu")

    bank_detail_by_legacy: dict[int, BankaHesabi] = {}
    for account in bank_accounts:
        detail_uuid = _bank_uuid(account.id)
        detail = target.scalar(select(BankaHesabi).where(BankaHesabi.uuid == detail_uuid))
        if detail is None:
            ref = mapping.banka_hesap_referanslari[account.id]
            detail = BankaHesabi(
                finansal_urun_id=products[f"LEGACY_HESAP_{account.id:04d}"].id,
                hesap_turu="VADESIZ",
                hesap_numarasi_sonu=ref.hesap_numarasi_sonu,
                iban_sonu=ref.iban_sonu,
                sube_kodu=None,
                acilis_amaci=None,
                uuid=detail_uuid,
                olusturan_kullanici_id=creator_id,
            )
            target.add(detail)
            target.flush()
            inserted["banka_hesabi"] += 1
            checkpoint()
        bank_detail_by_legacy[account.id] = detail

    for account in card_accounts:
        detail_uuid = _card_account_uuid(account.id)
        detail = target.scalar(select(KartHesabi).where(KartHesabi.uuid == detail_uuid))
        if detail is None:
            detail = KartHesabi(
                finansal_urun_id=products[f"LEGACY_HESAP_{account.id:04d}"].id,
                bagli_odeme_banka_hesabi_id=None,
                kart_programi=None,
                kart_segmenti=None,
                hesap_kesim_gunu=None,
                son_odeme_gunu=None,
                otomatik_odeme_talimati_turu=None,
                uuid=detail_uuid,
                olusturan_kullanici_id=creator_id,
            )
            target.add(detail)
            target.flush()
            inserted["kart_hesabi"] += 1
            checkpoint()
        suffix = mapping.kart_sonlari[account.id]
        card_uuid = _card_uuid(account.id, suffix)
        if target.scalar(select(Kart).where(Kart.uuid == card_uuid)) is None:
            target.add(
                Kart(
                    kart_hesabi_id=detail.id,
                    bagli_banka_hesabi_id=None,
                    kart_hamili_kisi_id=person.id,
                    yeniledigi_kart_id=None,
                    kart_sonu=suffix,
                    kart_turu="KREDI",
                    kart_formu="FIZIKSEL",
                    hamil_turu="ASIL",
                    marka=None,
                    durum="AKTIF" if account.aktif else "KAPALI",
                    verilis_tarihi=None,
                    son_kullanma_ayi=None,
                    son_kullanma_yili=None,
                    kapama_tarihi=None,
                    kapama_nedeni=None,
                    ad=account.ad,
                    uuid=card_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["kart"] += 1
            checkpoint()
        if account.limit_tutari is not None:
            snapshot_uuid = _card_snapshot_uuid(account)
            if (
                target.scalar(
                    select(KartDurumGoruntusu).where(KartDurumGoruntusu.uuid == snapshot_uuid)
                )
                is None
            ):
                target.add(
                    KartDurumGoruntusu(
                        kart_hesabi_id=detail.id,
                        durum_zamani=account.olusturulma_zamani,
                        kart_limiti=account.limit_tutari,
                        kullanilabilir_limit=None,
                        guncel_borc=None,
                        ekstre_borcu=None,
                        asgari_odeme=None,
                        gelecek_taksit_toplami=None,
                        para_birimi=account.para_birimi,
                        kaynak_sistemi="LEGACY_HESAP",
                        aciklama=None,
                        uuid=snapshot_uuid,
                        olusturan_kullanici_id=creator_id,
                    )
                )
                inserted["kart_durum_goruntusu"] += 1
                checkpoint()

    debt = _overdraft(source)
    parent_detail = bank_detail_by_legacy[mapping.ek_hesap_bagli_hesap_id]
    parent_product = products[f"LEGACY_HESAP_{mapping.ek_hesap_bagli_hesap_id:04d}"]
    product_uuid = _overdraft_uuid(debt.id)
    product = target.scalar(select(FinansalUrun).where(FinansalUrun.uuid == product_uuid))
    if product is None:
        product = FinansalUrun(
            kurum_id=parent_product.kurum_id,
            kurum_birimi_id=parent_product.kurum_birimi_id,
            ust_finansal_urun_id=parent_product.id,
            urun_kodu=f"LEGACY_BORC_KALEMI_{debt.id:04d}",
            urun_turu="EK_HESAP",
            durum="AKTIF" if debt.aktif else "KAPALI",
            detay_durumu="BEKLIYOR",
            acilis_tarihi=None,
            kapanis_tarihi=None,
            para_birimi=debt.para_birimi,
            ad="Ek Hesap",
            aciklama=None,
            uuid=product_uuid,
            olusturan_kullanici_id=creator_id,
            versiyon_no=1,
        )
        target.add(product)
        target.flush()
        inserted["ek_hesap_urun"] += 1
        checkpoint()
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
        inserted["ek_hesap_sahibi"] += 1
        checkpoint()
    ref = mapping.banka_hesap_referanslari[mapping.ek_hesap_bagli_hesap_id]
    suffix = ref.hesap_numarasi_sonu or ref.iban_sonu
    if suffix is None:
        raise BankaKartAktarimHatasi("Ek hesap icin maskeli bagli hesap referansi eksik")
    reference_uuid = uuid_lib.uuid5(
        REFERANS_UUID_NAMESPACE, f"{product_uuid}:HESAP_SONU:{suffix}:LEGACY_BORC_KALEMI"
    )
    if (
        target.scalar(
            select(FinansalUrunReferansi).where(FinansalUrunReferansi.uuid == reference_uuid)
        )
        is None
    ):
        target.add(
            FinansalUrunReferansi(
                finansal_urun_id=product.id,
                referans_turu="HESAP_SONU",
                referans_sonu=suffix,
                kaynak_sistemi="LEGACY_BORC_KALEMI",
                gecerlilik_baslangic_tarihi=None,
                gecerlilik_bitis_tarihi=None,
                uuid=reference_uuid,
                olusturan_kullanici_id=creator_id,
            )
        )
        inserted["ek_hesap_referansi"] += 1
        checkpoint()
    detail_uuid = _overdraft_detail_uuid(debt.id)
    overdraft_detail = target.scalar(select(EkHesap).where(EkHesap.uuid == detail_uuid))
    if overdraft_detail is None:
        overdraft_detail = EkHesap(
            finansal_urun_id=product.id,
            bagli_banka_hesabi_id=parent_detail.id,
            sozlesme_referansi=None,
            kullandirim_faiz_orani=None,
            baslangic_tarihi=None,
            bitis_tarihi=None,
            durum="AKTIF" if debt.aktif else "KAPALI",
            uuid=detail_uuid,
            olusturan_kullanici_id=creator_id,
        )
        target.add(overdraft_detail)
        target.flush()
        inserted["ek_hesap"] += 1
        checkpoint()
    snapshot_uuid = _overdraft_snapshot_uuid(debt)
    if (
        target.scalar(
            select(EkHesapDurumGoruntusu).where(EkHesapDurumGoruntusu.uuid == snapshot_uuid)
        )
        is None
    ):
        target.add(
            EkHesapDurumGoruntusu(
                ek_hesap_id=overdraft_detail.id,
                durum_zamani=debt.durum_tarihi,
                limit_tutari=None,
                kullanilan_borc=debt.tutar,
                kalan_limit=None,
                para_birimi=debt.para_birimi,
                kaynak_sistemi="LEGACY_BORC_KALEMI",
                aciklama=None,
                uuid=snapshot_uuid,
                olusturan_kullanici_id=creator_id,
            )
        )
        inserted["ek_hesap_durum_goruntusu"] += 1
        checkpoint()
    target.flush()
    result = verify_bank_cards(source, target, mapping)
    result.eklenen = inserted
    result.canonical_islem_degismedi = canonical_before == int(
        source.scalar(select(func.count()).select_from(Islem)) or 0
    )
    if not result.canonical_islem_degismedi:
        raise BankaKartAktarimHatasi("Canonical hareketler degisti")
    return result
