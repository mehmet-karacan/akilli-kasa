"""Mutabakat karari testleri (gecis plani G5, risk R-05).

Testler izole gecici semada calisir; uretim veritabanina DOKUNMAZ.
"""

from __future__ import annotations

import json
import uuid as uuid_modulu
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from akilli_kasa.v2 import metadata  # noqa: F401
from akilli_kasa.v2.hareket import Islem, IslemAyagi, IslemKaynagi, MutabakatAdayi
from akilli_kasa.v2.ice_aktarma.mutabakat_karari import (
    KararHatasi,
    MutabakatKarariUygulayici,
)
from akilli_kasa.v2.kimlik import DenetimOlayi
from akilli_kasa.v2.koruma import kurulum_ifadeleri
from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.temel import Base


@pytest.fixture(scope="module")
def engine(v2_test_url: str) -> Iterator[Engine]:
    motor = v2_engine_olustur(v2_test_url)
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(engine: Engine) -> Iterator[Session]:
    ad = f"v2_kar_{uuid_modulu.uuid4().hex[:12]}"
    with engine.begin() as baglanti:
        baglanti.execute(text(f'CREATE SCHEMA "{ad}"'))
    try:
        with engine.connect() as baglanti:
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            Base.metadata.create_all(baglanti)
            # Koruma tetikleyicileri de kurulur: karar uygulayicinin
            # IMMUTABLE tablolara dokunmadigi ancak korumalar ACIKKEN
            # kanitlanabilir. `create_all` tek basina onlari kurmaz.
            for ifade in kurulum_ifadeleri():
                baglanti.execute(text(ifade))
            baglanti.commit()
            baglanti.execute(text(f'SET search_path TO "{ad}"'))
            _temel_veri(baglanti)
            fabrika = sessionmaker(bind=baglanti, expire_on_commit=False)
            with fabrika() as session:
                session.execute(text(f'SET search_path TO "{ad}"'))
                yield session
    finally:
        with engine.begin() as baglanti:
            baglanti.execute(text(f'DROP SCHEMA IF EXISTS "{ad}" CASCADE'))


def _temel_veri(baglanti: Connection) -> None:
    """Iki urun, iki kaynak kayit, iki tek ayakli islem ve bir aday."""

    baglanti.execute(
        text(
            "INSERT INTO kullanici (id, kullanici_adi, kullanici_turu, durum, versiyon_no, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 'sistem', 'SISTEM', 'AKTIF', 1, gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kurum (id, kurum_kodu, kurum_turu, durum, kisa_ad, versiyon_no, "
            "uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE "
            "VALUES (1, 'HALKBANK', 'BANKA', 'AKTIF', 'Halkbank', 1, gen_random_uuid(), "
            "now(), 1)"
        )
    )
    for urun_id, tur, ad in ((1, "BANKA_HESABI", "HESAP *0964"), (2, "KART_HESABI", "KART *7373")):
        baglanti.execute(
            text(
                "INSERT INTO finansal_urun (id, kurum_id, urun_turu, durum, gorunen_ad, "
                "para_birimi, versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) "
                "OVERRIDING SYSTEM VALUE VALUES (:id, 1, :tur, 'AKTIF', :ad, 'TRY', 1, "
                "gen_random_uuid(), now(), 1)"
            ),
            {"id": urun_id, "tur": tur, "ad": ad},
        )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_dosya (id, sha256, manifest_yol_hmac, boyut_bayt, uzanti, "
            "gorunen_ad, orijinal_ad_sifreli, saklanan_yol_sifreli, ilk_gorulme_zamani, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES "
            "(1, repeat('a',64), repeat('b',64), 10, '.pdf', 'Belge [00000001]', '\\x00', "
            "'\\x00', now(), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO kaynak_isleme (id, kaynak_dosya_id, isleyici_adi, isleyici_surumu, "
            "deneme_no, calistirici_turu, durum, baslama_zamani, bitis_zamani, "
            "uretilen_kayit_sayisi, ozet_hash, uuid, olusturulma_zamani, olusturan_kullanici_id) "
            "OVERRIDING SYSTEM VALUE VALUES (1, 1, 'P', '1.0', 1, 'TOPLU', 'TAMAMLANDI', "
            "now(), now(), 2, repeat('c',64), gen_random_uuid(), now(), 1)"
        )
    )
    baglanti.execute(
        text(
            "INSERT INTO belge_siniflandirma (id, kaynak_isleme_id, belge_ailesi, dedektor_adi, "
            "dedektor_surumu, guven_skoru, ice_aktarma_politikasi, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, 'X', 'D', '1.0', "
            "1.0, 'AUTHORITATIVE_STATEMENT_SOURCE', gen_random_uuid(), now(), 1)"
        )
    )
    for kayit_id in (1, 2):
        baglanti.execute(
            text(
                "INSERT INTO kaynak_kayit (id, kaynak_isleme_id, belge_siniflandirma_id, "
                "sira_no, metin_kaynagi, ham_metin, ham_alanlar, tutar, para_birimi, "
                "islem_tarihi, kayit_turu, uuid, olusturulma_zamani, olusturan_kullanici_id) "
                "OVERRIDING SYSTEM VALUE VALUES (:id, 1, 1, :id, 'METIN_KATMANI', 'satir', "
                "CAST(:a AS jsonb), 537.00, 'TRY', DATE '2026-01-12', 'HESAP_HAREKETI', "
                "gen_random_uuid(), now(), 1)"
            ),
            {"id": kayit_id, "a": json.dumps({})},
        )
    baglanti.commit()


def _islem_kur(session: Session, islem_id: int, urun_id: int, yon: str, tutar: str) -> None:
    session.execute(
        text(
            "INSERT INTO islem (id, olay_tarihi, olay_turu, durum, kaynak_niteligi, aciklama, "
            "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING SYSTEM "
            "VALUE VALUES (:id, DATE '2026-01-12', 'HARCAMA', 'TASLAK', 'KESIN', 'Kart odemesi', "
            "1, gen_random_uuid(), now(), 1)"
        ),
        {"id": islem_id},
    )
    session.execute(
        text(
            "INSERT INTO islem_ayagi (islem_id, finansal_urun_id, yon, tutar, para_birimi, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) VALUES (:id, :urun, :yon, "
            "CAST(:tutar AS numeric), 'TRY', gen_random_uuid(), now(), 1)"
        ),
        {"id": islem_id, "urun": urun_id, "yon": yon, "tutar": tutar},
    )
    session.execute(
        text(
            "INSERT INTO islem_kaynagi (islem_id, kaynak_kayit_id, kanit_turu, uuid, "
            "olusturulma_zamani, olusturan_kullanici_id) VALUES (:id, :id, 'KAYNAK_KAYIT', "
            "gen_random_uuid(), now(), 1)"
        ),
        {"id": islem_id},
    )
    # Acik kimlikle INSERT identity dizisini ILERLETMEZ; sonraki ORM
    # insert'i ayni kimligi denerdi.
    session.execute(
        text("SELECT setval(pg_get_serial_sequence('islem', 'id'), (SELECT max(id) FROM islem))")
    )
    session.flush()


def _aday_kur(session: Session, skor: str = "0.9500") -> MutabakatAdayi:
    session.execute(
        text(
            "INSERT INTO mutabakat_adayi (id, sol_kaynak_kayit_id, sag_kaynak_kayit_id, "
            "aday_turu, skor, durum, versiyon_no, uuid, olusturulma_zamani, "
            "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, 2, 'KART_ODEMESI', "
            "CAST(:skor AS numeric), 'ACIK', 1, gen_random_uuid(), now(), 1)"
        ),
        {"skor": skor},
    )
    session.flush()
    aday = session.scalar(select(MutabakatAdayi))
    assert aday is not None
    return aday


class TestMutabakatKarari:
    def test_onay_iki_ayakli_transfer_uretir(self, oturum: Session) -> None:
        """Invariant I-C2 - Transferin hem '+' hem '-' ayagi olmali."""

        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "+", "537.00")
        aday = _aday_kur(oturum)

        sonuc = MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")
        oturum.flush()

        assert sonuc.uretilen_islem_uuid is not None
        transfer = oturum.scalar(select(Islem).where(Islem.olay_turu == "TRANSFER"))
        assert transfer is not None
        ayaklar = list(oturum.scalars(select(IslemAyagi).where(IslemAyagi.islem_id == transfer.id)))
        assert {ayak.yon for ayak in ayaklar} == {"+", "-"}
        assert sum(a.tutar if a.yon == "+" else -a.tutar for a in ayaklar) == Decimal("0")

    def test_eski_islemler_silinmez_iptal_edilir(self, oturum: Session) -> None:
        """Kanit izleri korunur; canonical akistan CIKAR."""

        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "+", "537.00")
        aday = _aday_kur(oturum)

        sonuc = MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")
        oturum.flush()

        assert sonuc.iptal_edilen_islem == 2
        eskiler = list(oturum.scalars(select(Islem).where(Islem.id.in_([1, 2]))))
        assert len(eskiler) == 2
        assert {islem.durum for islem in eskiler} == {"IPTAL"}

    def test_transfer_her_iki_kaynaga_baglanir(self, oturum: Session) -> None:
        """Karar K-04 - Kanitsiz finansal kayit uretilemez."""

        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "+", "537.00")
        aday = _aday_kur(oturum)
        MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")
        oturum.flush()

        transfer = oturum.scalar(select(Islem).where(Islem.olay_turu == "TRANSFER"))
        assert transfer is not None
        kanitlar = list(
            oturum.scalars(select(IslemKaynagi).where(IslemKaynagi.islem_id == transfer.id))
        )
        assert {kanit.kaynak_kayit_id for kanit in kanitlar} == {1, 2}

    def test_ayni_yonlu_ayaklar_birlestirilmez(self, oturum: Session) -> None:
        """Iki cikis bir transfer OLUSTURMAZ."""

        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "-", "537.00")
        aday = _aday_kur(oturum)

        with pytest.raises(KararHatasi, match="ZIT YONLU"):
            MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")

    def test_farkli_tutarli_ayaklar_birlestirilmez(self, oturum: Session) -> None:
        """Invariant I-C3."""

        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "+", "500.00")
        aday = _aday_kur(oturum)

        with pytest.raises(KararHatasi, match="esit olmalidir"):
            MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")

    def test_red_islem_uretmez(self, oturum: Session) -> None:
        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "+", "537.00")
        aday = _aday_kur(oturum)

        sonuc = MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "REDDEDILDI")
        oturum.flush()

        assert sonuc.uretilen_islem_uuid is None
        assert oturum.scalar(select(Islem).where(Islem.olay_turu == "TRANSFER")) is None
        assert aday.durum == "REDDEDILDI"

    def test_karara_baglanmis_aday_ikinci_kez_karara_baglanmaz(self, oturum: Session) -> None:
        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "+", "537.00")
        aday = _aday_kur(oturum)
        uygulayici = MutabakatKarariUygulayici(kullanici_id=1)
        uygulayici.uygula(oturum, aday, "ONAYLANDI")
        oturum.flush()

        with pytest.raises(KararHatasi, match="zaten karara baglanmis"):
            uygulayici.uygula(oturum, aday, "REDDEDILDI")

    def test_her_karar_denetim_olayi_uretir(self, oturum: Session) -> None:
        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "+", "537.00")
        aday = _aday_kur(oturum)
        MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")
        oturum.flush()

        olay = oturum.scalar(select(DenetimOlayi))
        assert olay is not None
        assert olay.olay_turu == "MUTABAKAT_ADAYI_ONAYLANDI"
        assert olay.hedef_tablo == "mutabakat_adayi"
        # Denetim ozeti ham metin ya da tutar TASIMAZ (kural R-05).
        assert olay.ozet is not None
        assert "tutar" not in olay.ozet
        assert "ham_metin" not in olay.ozet

    def test_karar_degistirilemez_yeni_karar_yazilir(self, oturum: Session) -> None:
        """`mutabakat_karari` IMMUTABLE'dir."""

        _islem_kur(oturum, 1, 1, "-", "537.00")
        _islem_kur(oturum, 2, 2, "+", "537.00")
        aday = _aday_kur(oturum)
        MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")
        oturum.commit()

        with pytest.raises(Exception, match="(?i)immutable|degistirilemez|update"):
            oturum.execute(text("UPDATE mutabakat_karari SET karar = 'REDDEDILDI'"))
            oturum.flush()


class TestBordroBankaKarari:
    """Bordro bir TRANSFER DEGILDIR.

    Bordro odenecek tutari bildirir, banka girisi o odemenin
    gerceklestigini gosterir; ikisi ayri nesnelerdir ve ikisi de
    dogrudur. Transfer gibi birlestirmek, bordroyu bir hesap gibi ele
    almak olurdu.
    """

    def _kur(self, oturum: Session) -> MutabakatAdayi:
        _islem_kur(oturum, 1, 1, "+", "537.00")
        oturum.execute(
            text(
                "INSERT INTO kisi (id, ad, soyad, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 'Mehmet', "
                "'Karacan', 1, gen_random_uuid(), now(), 1)"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO personel (id, kisi_id, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, 1, "
                "gen_random_uuid(), now(), 1)"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO istihdam (id, personel_id, kurum_id, durum, baslangic_tarihi, "
                "versiyon_no, uuid, olusturulma_zamani, olusturan_kullanici_id) OVERRIDING "
                "SYSTEM VALUE VALUES (1, 1, 1, 'AKTIF', DATE '2022-11-14', 1, "
                "gen_random_uuid(), now(), 1)"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO bordro_kaydi (id, istihdam_id, kaynak_dosya_id, donem_yili, "
                "donem_ayi, brut_kazanc, net_odenen, para_birimi, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 1, 1, 2026, 1, "
                "1000.00, 537.00, 'TRY', gen_random_uuid(), now(), 1)"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO bordro_kalemi (bordro_kaydi_id, kaynak_kayit_id, sira_no, "
                "kalem_turu, kalem_adi, tutar, para_birimi, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) VALUES (1, 2, 1, 'KAZANC', 'Aylik', 537.00, 'TRY', "
                "gen_random_uuid(), now(), 1)"
            )
        )
        oturum.execute(
            text(
                "INSERT INTO mutabakat_adayi (id, sol_kaynak_kayit_id, sag_kaynak_kayit_id, "
                "aday_turu, skor, durum, versiyon_no, uuid, olusturulma_zamani, "
                "olusturan_kullanici_id) OVERRIDING SYSTEM VALUE VALUES (1, 2, 1, "
                "'BORDRO_BANKA', 0.95, 'ACIK', 1, gen_random_uuid(), now(), 1)"
            )
        )
        oturum.flush()
        aday = oturum.scalar(select(MutabakatAdayi))
        assert aday is not None
        return aday

    def test_transfer_uretmez_ve_islem_iptal_etmez(self, oturum: Session) -> None:
        aday = self._kur(oturum)
        sonuc = MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")
        oturum.flush()

        assert sonuc.uretilen_islem_uuid is None
        assert sonuc.iptal_edilen_islem == 0
        assert oturum.scalar(select(Islem).where(Islem.olay_turu == "TRANSFER")) is None
        # Banka islemi yerinde ve ONAYLI kaldi.
        islem = oturum.get(Islem, 1)
        assert islem is not None
        assert islem.durum == "ONAYLI"

    def test_bordro_ile_islem_arasinda_kanit_bagi_kurulur(self, oturum: Session) -> None:
        aday = self._kur(oturum)
        MutabakatKarariUygulayici(kullanici_id=1).uygula(oturum, aday, "ONAYLANDI")
        oturum.flush()

        bag = oturum.execute(
            text(
                "SELECT bordro_kaydi_id, islem_id, eslesen_tutar, eslesme_durumu "
                "FROM bordro_odeme_eslesmesi"
            )
        ).one_or_none()
        assert bag is not None
        assert bag[0] == 1
        assert bag[3] == "ONAYLANDI"
