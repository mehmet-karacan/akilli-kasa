import zipfile
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import KaynakDosya, KaynakIsleme, KaynakKayit
from akilli_kasa.ice_aktarma.service import IceAktarmaServisi
from akilli_kasa.ice_aktarma.whatsapp import HamKayitDTO, ParseSonucu


class ParmakIzliParser:
    ad = "sentetik_banka"
    surum = "1.0"

    def parse(self, _yol) -> ParseSonucu:
        return ParseSonucu(
            [
                HamKayitDTO(
                    sira_no=1,
                    ham_metin="Sentetik hareket",
                    islem_zamani=datetime(2026, 1, 2, 12),
                    aciklama="Sentetik hareket",
                    gonderen=None,
                    kayit_turu="BANKA_HAREKETI",
                    tutar=Decimal("10.00"),
                    para_birimi="TRY",
                    ham_veri={"parmak_izi": "sentetik-parmak-izi"},
                )
            ],
            0,
        )


class SentetikRegistry:
    def sec(self, _yol) -> ParmakIzliParser:
        return ParmakIzliParser()


class HataliParser:
    ad = "sentetik_hatali"
    surum = "1.0"

    def parse(self, _yol) -> ParseSonucu:
        raise OSError("Sentetik parser hatasi")


class HataliRegistry:
    def sec(self, _yol) -> HataliParser:
        return HataliParser()


class TarihsizParser:
    ad = "sentetik_tarihsiz"
    surum = "1.0"

    def parse(self, _yol) -> ParseSonucu:
        return ParseSonucu(
            [
                HamKayitDTO(
                    sira_no=1,
                    ham_metin="Tarihsiz finansal aday",
                    islem_zamani=None,
                    aciklama="Tarihsiz finansal aday",
                    gonderen=None,
                    kayit_turu="GORSEL_OCR",
                    tutar=Decimal("10.00"),
                )
            ],
            0,
        )


class TarihsizRegistry:
    def sec(self, _yol) -> TarihsizParser:
        return TarihsizParser()


def test_idempotent_ve_atomik_import(tmp_path) -> None:
    yol = tmp_path / "sentetik.zip"
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr("chat.txt", "14.08.2026, 09:10 - Kisi A: Ornek Market 10 TL")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        servis = IceAktarmaServisi(session)
        _, ilk = servis.ice_aktar(yol)
        _, ikinci = servis.ice_aktar(yol)
        assert ilk is True and ikinci is False
        assert session.scalar(select(func.count()).select_from(KaynakKayit)) == 1
        isleme = session.scalar(select(KaynakIsleme))
        assert isleme is not None
        assert isleme.durum == "TAMAMLANDI"
        kayit = session.scalar(select(KaynakKayit))
        assert kayit is not None
        assert kayit.kaynak_isleme_id == isleme.id


def test_bilinmeyen_tur_kayit_birakmaz(tmp_path) -> None:
    yol = tmp_path / "bilinmeyen.bin"
    yol.write_bytes(b"sentetik")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session, pytest.raises(ValueError):
        IceAktarmaServisi(session).ice_aktar(yol)
        assert session.scalar(select(func.count()).select_from(KaynakKayit)) == 0


def test_parser_hatasi_kaynak_durumunu_korur(tmp_path) -> None:
    yol = tmp_path / "hatali.pdf"
    yol.write_bytes(b"sentetik-hatali")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session, pytest.raises(OSError):
        IceAktarmaServisi(session, HataliRegistry()).ice_aktar(yol)

    with Session(engine) as session:
        kaynak = session.scalar(select(KaynakDosya))
        assert kaynak is not None
        assert kaynak.durum == "HATALI"
        assert kaynak.parser_adi == "sentetik_hatali"
        assert kaynak.hata_ozeti == "OSError"
        assert session.scalar(select(func.count()).select_from(KaynakKayit)) == 0
        isleme = session.scalar(select(KaynakIsleme))
        assert isleme is not None
        assert isleme.durum == "BASARISIZ"
        assert isleme.hata_kodu == "OSError"


def test_tarihsiz_finansal_aday_karantinaya_alinir(tmp_path) -> None:
    yol = tmp_path / "tarihsiz.png"
    yol.write_bytes(b"sentetik-tarihsiz")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        servis = IceAktarmaServisi(session, TarihsizRegistry())
        kaynak, ilk = servis.ice_aktar(yol)
        _, ikinci = servis.ice_aktar(yol)

        assert ilk is True
        assert ikinci is False
        assert kaynak.durum == "KARANTINA"
        assert kaynak.hata_ozeti == "FINANSAL_ADAY_TARIHI_EKSIK"
        assert session.scalar(select(func.count()).select_from(KaynakKayit)) == 1


def test_farkli_dosyalardaki_ayni_banka_hareketi_ham_kanit_olarak_korunur(tmp_path) -> None:
    ilk = tmp_path / "ilk.pdf"
    ikinci = tmp_path / "ikinci.pdf"
    ilk.write_bytes(b"sentetik-bir")
    ikinci.write_bytes(b"sentetik-iki")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        servis = IceAktarmaServisi(session, SentetikRegistry())
        servis.ice_aktar(ilk)
        servis.ice_aktar(ikinci)
        assert session.scalar(select(func.count()).select_from(KaynakKayit)) == 2
        assert session.scalar(select(func.count()).select_from(KaynakIsleme)) == 2


def test_yeniden_isleme_ham_kaydi_silmez_ve_yeni_kosu_olusturur(tmp_path) -> None:
    yol = tmp_path / "sentetik.pdf"
    yol.write_bytes(b"sentetik")
    engine = engine_olustur(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        servis = IceAktarmaServisi(session, SentetikRegistry())
        servis.ice_aktar(yol)
        servis.ice_aktar(yol, yeniden_isle=True)
        assert session.scalar(select(func.count()).select_from(KaynakKayit)) == 1
        assert session.scalar(select(func.count()).select_from(KaynakIsleme)) == 2
