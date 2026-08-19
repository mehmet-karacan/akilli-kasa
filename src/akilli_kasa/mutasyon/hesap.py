"""Normalize banka hesabi katalog yazma kurallari."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.banka_kart.models import BankaHesabi
from akilli_kasa.finansal_urun.models import FinansalUrun, FinansalUrunSahibi
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum

HESAP_TURLERI = frozenset({"VADESIZ", "VADELI", "MAAS", "BIRIKIM", "DIGER"})


def _hesap_json(product: FinansalUrun, detail: BankaHesabi) -> dict:
    return {
        "id": product.id,
        "uuid": product.uuid,
        "ad": product.ad,
        "tur": "banka",
        "urun_turu": product.urun_turu,
        "hesap_turu": detail.hesap_turu,
        "para_birimi": product.para_birimi,
        "aktif": product.durum == "AKTIF",
        "kurum_id": product.kurum_id,
        "hesap_numarasi_sonu": detail.hesap_numarasi_sonu,
        "iban_sonu": detail.iban_sonu,
    }


def hesaplari_listele(session: Session) -> list[dict]:
    rows = session.execute(
        select(FinansalUrun, BankaHesabi)
        .join(BankaHesabi, BankaHesabi.finansal_urun_id == FinansalUrun.id)
        .where(FinansalUrun.urun_turu == "BANKA_HESABI")
        .order_by(FinansalUrun.ad, FinansalUrun.id)
    ).all()
    return [_hesap_json(product, detail) for product, detail in rows]


def hesap_olustur(
    session: Session,
    *,
    ad: str,
    para_birimi: str,
    kurum_id: int | None,
    hesap_turu: str,
    hesap_numarasi_sonu: str | None,
    iban_sonu: str | None,
    olusturan_kullanici_id: int,
) -> dict:
    temiz_ad = ad.strip()
    if not temiz_ad:
        raise ValueError("Hesap adi bos olamaz")
    para_birimi = para_birimi.strip().upper()
    if len(para_birimi) != 3 or not para_birimi.isalpha():
        raise ValueError("Para birimi uc harfli kod olmalidir")
    hesap_turu = hesap_turu.strip().upper()
    if hesap_turu not in HESAP_TURLERI:
        raise ValueError("Hesap turu gecersiz")
    if kurum_id is None:
        raise ValueError("Banka hesabi icin kurum_id zorunludur")
    kurum = session.get(Kurum, kurum_id)
    if kurum is None or kurum.kurum_turu != "BANKA" or kurum.durum != "AKTIF":
        raise ValueError("Etkin banka kurumu bulunamadi")
    creator = session.get(Kullanici, olusturan_kullanici_id)
    if creator is None or creator.kisi_id is None:
        raise ValueError("Hesap sahibi insan kullanici bulunamadi")
    for referans in (hesap_numarasi_sonu, iban_sonu):
        if referans is not None and (len(referans) != 4 or not referans.isdigit()):
            raise ValueError("Hesap ve IBAN sonu dort rakam olmalidir")

    identity = uuid.uuid4()
    product = FinansalUrun(
        kurum_id=kurum.id,
        urun_kodu=f"MANUEL_BANKA_HESABI_{identity.hex.upper()}",
        urun_turu="BANKA_HESABI",
        durum="AKTIF",
        detay_durumu="BEKLIYOR",
        para_birimi=para_birimi,
        ad=temiz_ad,
        uuid=identity,
        olusturan_kullanici_id=creator.id,
        versiyon_no=1,
    )
    session.add(product)
    session.flush()
    detail = BankaHesabi(
        finansal_urun_id=product.id,
        hesap_turu=hesap_turu,
        hesap_numarasi_sonu=hesap_numarasi_sonu,
        iban_sonu=iban_sonu,
        olusturan_kullanici_id=creator.id,
    )
    session.add_all(
        [
            detail,
            FinansalUrunSahibi(
                finansal_urun_id=product.id,
                kisi_id=creator.kisi_id,
                sahiplik_rolu="SAHIP",
                birincil_mi=True,
                olusturan_kullanici_id=creator.id,
                versiyon_no=1,
            ),
        ]
    )
    session.flush()
    return _hesap_json(product, detail)
