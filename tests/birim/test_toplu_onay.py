from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Hesap, Islem, IslemKaynagi, KaynakDosya, KaynakKayit
from akilli_kasa.onay.service import KaynakTopluOnayServisi


def _kaynak_dosya(session: Session, sira: int) -> KaynakDosya:
    dosya = KaynakDosya(
        sha256=str(sira).zfill(64),
        orijinal_ad=f"sentetik-{sira}.pdf",
        saklanan_yol=f"/sentetik/{sira}.pdf",
        kaynak_turu="sentetik",
        boyut_bayt=1,
    )
    session.add(dosya)
    session.flush()
    return dosya


def test_toplu_onay_yonleri_korur_ve_farkli_kaynaklari_birlestirir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'onay.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        kart = _kaynak_dosya(session, 1)
        banka = _kaynak_dosya(session, 2)
        session.add_all(
            [
                KaynakKayit(
                    kaynak_dosya_id=kart.id,
                    sira_no=1,
                    ham_metin="Sentetik kart ödemesi",
                    ham_veri={"kart_sonu": "9999"},
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("100"),
                    aciklama="Sentetik kart ödemesi",
                    kayit_turu="KART_ODEMESI",
                ),
                KaynakKayit(
                    kaynak_dosya_id=banka.id,
                    sira_no=1,
                    ham_metin="Sentetik kart odeme",
                    ham_veri={"yon": "GIDER"},
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("100"),
                    aciklama="Sentetik kart odeme",
                    kayit_turu="BANKA_HAREKETI",
                ),
                KaynakKayit(
                    kaynak_dosya_id=banka.id,
                    sira_no=2,
                    ham_metin="Sentetik bilgi",
                    ham_veri={"yon": "GIDER"},
                    islem_zamani=datetime(2026, 1, 2),
                    tutar=Decimal("0"),
                    aciklama="Sentetik bilgi",
                    kayit_turu="BANKA_HAREKETI",
                ),
            ]
        )
        session.commit()

        sonuc = KaynakTopluOnayServisi(session).onayla(999)

        assert sonuc.olusturulan == 1
        assert sonuc.eslestirilen == 1
        assert sonuc.atlanan == 0
        assert session.scalar(select(func.count()).select_from(Islem)) == 1
        assert session.scalar(select(func.count()).select_from(IslemKaynagi)) == 2
        islem = session.scalar(select(Islem))
        assert islem.tur == "TRANSFER"
        assert islem.kaynak_hesap_id != islem.hedef_hesap_id


def test_halkbank_hareketi_halkbank_hesabina_yazilir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'halkbank-onay.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        dosya = _kaynak_dosya(session, 3)
        session.add(
            KaynakKayit(
                kaynak_dosya_id=dosya.id,
                sira_no=1,
                ham_metin="Sentetik fatura",
                ham_veri={"banka": "halkbank", "yon": "GIDER"},
                islem_zamani=datetime(2026, 1, 2),
                tutar=Decimal("25"),
                aciklama="Sentetik fatura",
                kayit_turu="BANKA_HAREKETI",
            )
        )
        session.commit()

        KaynakTopluOnayServisi(session).onayla(999)

        islem = session.scalar(select(Islem))
        hesap = session.get(Hesap, islem.kaynak_hesap_id)
        assert hesap.ad == "Halkbank vadesiz hesap"


def test_halkbank_hesap_referansi_ayri_hesaba_yazilir(tmp_path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'halkbank-hesap-ref.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        dosya = _kaynak_dosya(session, 4)
        session.add(
            KaynakKayit(
                kaynak_dosya_id=dosya.id,
                sira_no=1,
                ham_metin="Sentetik hesap hareketi",
                ham_veri={"banka": "halkbank", "yon": "GIDER", "hesap_sonu": "9999"},
                islem_zamani=datetime(2026, 1, 2),
                tutar=Decimal("25"),
                aciklama="Sentetik hesap hareketi",
                kayit_turu="BANKA_HAREKETI",
            )
        )
        session.commit()

        KaynakTopluOnayServisi(session).onayla(999)

        islem = session.scalar(select(Islem))
        hesap = session.get(Hesap, islem.kaynak_hesap_id)
        assert hesap.ad == "Halkbank vadesiz hesap •••• 9999"


def test_kart_hesaptan_aktarim_alacagi_iade_degil_transferdir() -> None:
    kaynak = KaynakKayit(
        kaynak_dosya_id=1,
        sira_no=1,
        ham_metin="4214-2181645HESAPTANAKTARIM4370İNTERAKTİF",
        ham_veri={"kart_sonu": "8518"},
        islem_zamani=datetime(2026, 2, 1),
        tutar=Decimal("91216.16"),
        aciklama="4214-2181645HESAPTANAKTARIM4370İNTERAKTİF",
        kayit_turu="KART_ALACAK_HAREKETI",
    )

    assert KaynakTopluOnayServisi._tur(kaynak) == "TRANSFER"
