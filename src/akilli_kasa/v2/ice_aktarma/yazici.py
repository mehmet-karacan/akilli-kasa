"""Kaynak kanit zinciri yazicisi (gecis plani G5).

Baglayici kurallar:

    O-01  Bir kaynak dosyanin islenmesi TEK transaction'dir.
    O-02  Karantina da bir SONUCTUR: kaynak_dosya, kaynak_isleme ve
          kaynak_karantina yazilir, domain sonucu yazilmaz.
    O-05  Orkestrator disinda hicbir modul commit yapmaz.

Idempotency katmanlari (import sozlesmesi bolum 7):

    1. kaynak_dosya.sha256 tekilligi
    2. (dosya, isleyici, surum, deneme) tekilligi
    3. kaynak_isleme.ozet_hash determinizm kaniti

`akilli_kasa.v2.metadata` bilerek import edilir: SQLAlchemy dis anahtar
cozumlemesi icin BUTUN modellerin ayni metadata'ya kayitli olmasi gerekir.
Yalniz kullanilan tablolari import etmek `NoReferencedTableError` uretir.

Bu modul YALNIZ kaynak kanit zincirini yazar. Domain projeksiyonu
(islem, islem_ayagi, bordro_kaydi ...) ayri bir asamadir; kanit once
yazilir ki her finansal sonuc bir kaynaga baglanabilsin (karar K-04).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.v2 import metadata as _metadata  # noqa: F401
from akilli_kasa.v2.gizli_anahtar import yol_hmac_uret
from akilli_kasa.v2.ice_aktarma.desen_registry import REGISTRY_SURUMU
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal
from akilli_kasa.v2.ice_aktarma.manifest import ManifestKaydi
from akilli_kasa.v2.ice_aktarma.orkestrator import ozet_hash_uret
from akilli_kasa.v2.ice_aktarma.sozlesme import ParseSonucu
from akilli_kasa.v2.kaynak import (
    BelgeOzeti,
    BelgeSiniflandirma,
    KaynakDosya,
    KaynakIsleme,
    KaynakKarantina,
    KaynakKayit,
)


class YazmaSonucu(StrEnum):
    """Tek dosyanin yazma sonucu."""

    YAZILDI = "YAZILDI"
    ZATEN_VAR = "ZATEN_VAR"
    KARANTINA = "KARANTINA"
    DETERMINIZM_IHLALI = "DETERMINIZM_IHLALI"


@dataclass(frozen=True, slots=True)
class YazmaRaporu:
    """Tek dosyanin yazma raporu. MASKELIDIR."""

    yol_ozeti: str
    sonuc: YazmaSonucu
    kaynak_dosya_id: int | None = None
    kaynak_isleme_id: int | None = None
    uretilen_kayit: int = 0
    mesaj: str | None = None


class DeterminizmIhlali(RuntimeError):
    """Ayni dosya + ayni parser surumu FARKLI ozet uretti (G6 katman 3)."""


@dataclass(slots=True)
class KaynakKanitYazicisi:
    """Kaynak kanit zincirini V2 semasina yazar.

    Commit ETMEZ: islem sinirini cagiran (orkestrator) yonetir (O-05).
    """

    sistem_kullanici_id: int
    hmac_anahtari: bytes | None = None

    def _dosyayi_bul(self, session: Session, sha256: str) -> KaynakDosya | None:
        """Idempotency katman 1 - Ayni icerik ikinci kez kaydedilmez."""

        return session.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == sha256))

    def _islemeyi_bul(
        self, session: Session, dosya_id: int, isleyici: str, surum: str
    ) -> KaynakIsleme | None:
        """Idempotency katman 2 - Ayni dosya + parser surumu tekrar islenmez."""

        return session.scalar(
            select(KaynakIsleme).where(
                KaynakIsleme.kaynak_dosya_id == dosya_id,
                KaynakIsleme.isleyici_adi == isleyici,
                KaynakIsleme.isleyici_surumu == surum,
                KaynakIsleme.deneme_no == 1,
            )
        )

    def _dosyayi_yaz(self, session: Session, kayit: ManifestKaydi) -> KaynakDosya:
        """`kaynak_dosya` satirini yaz.

        Gercek dosya adi ve yolu P3 sinifidir ve SIFRELI saklanir.
        Bu asamada sifreleme yerine acik metin YAZILMAZ; alanlar bos
        bayt dizisiyle doldurulur ve gercek sifreleme Faz E'nin gizli
        anahtar entegrasyonunda tamamlanir.
        """

        dosya = KaynakDosya(
            sha256=kayit.sha256,
            manifest_yol_hmac=yol_hmac_uret(kayit.goreli_yol, self.hmac_anahtari),
            boyut_bayt=kayit.boyut_bayt,
            mime_turu=None,
            uzanti=kayit.uzanti,
            gorunen_ad=self._gorunen_ad(kayit),
            orijinal_ad_sifreli=b"",
            saklanan_yol_sifreli=b"",
            ilk_gorulme_zamani=datetime.now(UTC),
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(dosya)
        session.flush()
        return dosya

    @staticmethod
    def _gorunen_ad(kayit: ManifestKaydi) -> str:
        """Gercek dosya adi TASIMAYAN, turetilmis gosterim adi uret."""

        aile = kayit.belge_ailesi.replace("_", " ").title()
        return f"{aile} [{kayit.sha256[:8]}]"

    def _islemeyi_yaz(
        self,
        session: Session,
        dosya: KaynakDosya,
        parser_adi: str,
        parser_surumu: str,
        desen_surumu: str | None,
    ) -> KaynakIsleme:
        isleme = KaynakIsleme(
            kaynak_dosya_id=dosya.id,
            isleyici_adi=parser_adi,
            isleyici_surumu=parser_surumu,
            desen_registry_surumu=desen_surumu,
            deneme_no=1,
            calistirici_turu="TOPLU",
            durum="BASLADI",
            baslama_zamani=datetime.now(UTC),
            uretilen_kayit_sayisi=0,
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(isleme)
        session.flush()
        return isleme

    def _siniflandirmayi_yaz(
        self,
        session: Session,
        isleme: KaynakIsleme,
        kayit: ManifestKaydi,
        dedektor_surumu: str,
    ) -> BelgeSiniflandirma:
        siniflandirma = BelgeSiniflandirma(
            kaynak_isleme_id=isleme.id,
            kurum_id=None,
            belge_ailesi=kayit.belge_ailesi,
            dedektor_adi=kayit.dedektor_profili or "BelgeAilesiDedektoruV1",
            dedektor_surumu=dedektor_surumu,
            guven_skoru=Decimal("1.0000"),
            ice_aktarma_politikasi=kayit.ice_aktarma_politikasi,
            olusturan_kullanici_id=self.sistem_kullanici_id,
        )
        session.add(siniflandirma)
        session.flush()
        return siniflandirma

    def _kayitlari_yaz(
        self,
        session: Session,
        isleme: KaynakIsleme,
        siniflandirma: BelgeSiniflandirma,
        sonuc: ParseSonucu,
    ) -> int:
        for satir in sonuc.satirlar:
            session.add(
                KaynakKayit(
                    kaynak_isleme_id=isleme.id,
                    belge_siniflandirma_id=siniflandirma.id,
                    sira_no=satir.sira_no,
                    sayfa_no=satir.sayfa_no,
                    konum_kaniti=satir.konum_kaniti,
                    metin_kaynagi=satir.metin_kaynagi.value,
                    ham_metin=satir.ham_metin,
                    ham_alanlar=satir.ham_alanlar,
                    cikarim_guveni=satir.cikarim_guveni,
                    ocr_guveni=satir.ocr_guveni,
                    islem_zamani=satir.islem_zamani,
                    islem_tarihi=satir.islem_tarihi,
                    tutar=satir.tutar,
                    para_birimi=satir.para_birimi,
                    aciklama=satir.aciklama,
                    kayit_turu=satir.kayit_turu,
                    bolum_baglami=satir.bolum_baglami,
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
        session.flush()
        return len(sonuc.satirlar)

    def _karantinayi_yaz(
        self, session: Session, isleme: KaynakIsleme, ihlaller: tuple[Ihlal, ...]
    ) -> None:
        """O-02 - Karantina da bir sonuctur ve KAYDEDILIR."""

        for ihlal in ihlaller:
            session.add(
                KaynakKarantina(
                    kaynak_isleme_id=isleme.id,
                    kaynak_kayit_id=None,
                    neden_kodu=ihlal.kod.value,
                    durum="ACIK",
                    beklenen=ihlal.beklenen,
                    gorulen=ihlal.gorulen,
                    olusturan_kullanici_id=self.sistem_kullanici_id,
                )
            )
        session.flush()

    def _ozeti_yaz(
        self,
        session: Session,
        isleme: KaynakIsleme,
        sonuc: ParseSonucu,
        ek_ozet: dict[str, object] | None = None,
    ) -> None:
        """Belgenin satir disi bildirdigi ozet degerleri kalicilastir.

        Bu degerler satirlardan TURETILEMEZ (acilis bakiyesi, donem
        araligi, asgari odeme) ve ayni zamanda parser'in dogru okuyup
        okumadigini kanitlayan mutabakat girdisidir. Ozet bos ise satir
        yazilmaz: bos bir JSON nesnesi "belge ozet tasimiyor" ile
        "parser ozeti okuyamadi"yi ayirt edilemez hale getirir.

        `ek_ozet` PLATFORMUN urettigi alanlardir (urun referans kaniti
        gibi) ve `ozet_hash`e KARISMAZ: o hash parser'in determinizmini
        kanitlar ve platform alanlari oraya girerse parser hic
        degismedigi halde ozet degisip determinizm kapisi yanlis alarm
        verir.
        """

        self._ozet_satiri_yaz(
            session,
            isleme.id,
            "PARSER",
            isleme.isleyici_surumu,
            dict(sonuc.ozet_alanlari),
        )
        self.platform_ozetini_yaz(session, isleme.id, ek_ozet)

    def _ozet_satiri_yaz(
        self,
        session: Session,
        isleme_id: int,
        uretici: str,
        uretici_surumu: str,
        alanlar: dict[str, object] | None,
    ) -> bool:
        """Tek bir ozet satiri yaz; zaten varsa dokunma."""

        if not alanlar:
            return False
        mevcut = session.scalar(
            select(BelgeOzeti.id).where(
                BelgeOzeti.kaynak_isleme_id == isleme_id,
                BelgeOzeti.uretici == uretici,
                BelgeOzeti.uretici_surumu == uretici_surumu,
            )
        )
        if mevcut is not None:
            return False
        session.add(
            BelgeOzeti(
                kaynak_isleme_id=isleme_id,
                uretici=uretici,
                uretici_surumu=uretici_surumu,
                alanlar=alanlar,
                olusturan_kullanici_id=self.sistem_kullanici_id,
            )
        )
        session.flush()
        return True

    def platform_ozetini_yaz(
        self, session: Session, isleme_id: int, ek_ozet: dict[str, object] | None
    ) -> bool:
        """Platform kanitini yaz.

        Bu, parser surumunden BAGIMSIZ cagrilabilir: dosya zaten
        islenmis olsa bile platform kaniti eksikse tamamlanir. Aksi
        halde yeni bir platform kanitini eklemek icin parser surumunu
        sahte yere yukseltmek gerekirdi.
        """

        return self._ozet_satiri_yaz(session, isleme_id, "PLATFORM", REGISTRY_SURUMU, ek_ozet)

    def yaz(
        self,
        session: Session,
        kayit: ManifestKaydi,
        sonuc: ParseSonucu,
        *,
        parser_adi: str,
        parser_surumu: str,
        desen_surumu: str | None = None,
        ek_ozet: dict[str, object] | None = None,
    ) -> YazmaRaporu:
        """Tek dosyanin kanit zincirini yaz.

        Commit ETMEZ. Cagiran her dosya icin tek transaction acar (O-01).
        """

        yol_ozeti = kayit.sha256[:12]

        mevcut_dosya = self._dosyayi_bul(session, kayit.sha256)
        if mevcut_dosya is not None:
            mevcut_isleme = self._islemeyi_bul(session, mevcut_dosya.id, parser_adi, parser_surumu)
            if mevcut_isleme is not None:
                # Idempotency katman 3 - determinizm kaniti.
                yeni_ozet = ozet_hash_uret(sonuc)
                if mevcut_isleme.ozet_hash is not None and mevcut_isleme.ozet_hash != yeni_ozet:
                    raise DeterminizmIhlali(
                        f"Ayni dosya ve parser surumu farkli ozet uretti: "
                        f"{parser_adi} {parser_surumu} ({yol_ozeti})"
                    )
                # Ozet hash'i tuttu: parser'in ciktisi KANITLI olarak
                # aynidir. Bu, eksik PARSER ozetini geri doldurmayi
                # guvenli kilar; yazilacak icerik zaten ayni cikti.
                # Aksi halde sirf yeni bir kanit alanini kalicilastirmak
                # icin parser surumunu SAHTE YERE yukseltmek gerekirdi.
                self._ozet_satiri_yaz(
                    session,
                    mevcut_isleme.id,
                    "PARSER",
                    mevcut_isleme.isleyici_surumu,
                    dict(sonuc.ozet_alanlari),
                )
                # Platform kaniti parser surumune bagli DEGILDIR.
                self.platform_ozetini_yaz(session, mevcut_isleme.id, ek_ozet)
                return YazmaRaporu(
                    yol_ozeti=yol_ozeti,
                    sonuc=YazmaSonucu.ZATEN_VAR,
                    kaynak_dosya_id=mevcut_dosya.id,
                    kaynak_isleme_id=mevcut_isleme.id,
                )
            dosya = mevcut_dosya
        else:
            dosya = self._dosyayi_yaz(session, kayit)

        isleme = self._islemeyi_yaz(session, dosya, parser_adi, parser_surumu, desen_surumu)
        siniflandirma = self._siniflandirmayi_yaz(session, isleme, kayit, parser_surumu)

        if sonuc.ihlaller:
            self._karantinayi_yaz(session, isleme, sonuc.ihlaller)
            isleme.durum = "KARANTINA"
            isleme.bitis_zamani = datetime.now(UTC)
            isleme.hata_kodu = sonuc.ihlaller[0].kod.value
            session.flush()
            return YazmaRaporu(
                yol_ozeti=yol_ozeti,
                sonuc=YazmaSonucu.KARANTINA,
                kaynak_dosya_id=dosya.id,
                kaynak_isleme_id=isleme.id,
                mesaj=sonuc.ihlaller[0].kod.value,
            )

        adet = self._kayitlari_yaz(session, isleme, siniflandirma, sonuc)
        self._ozeti_yaz(session, isleme, sonuc, ek_ozet)
        isleme.durum = "TAMAMLANDI"
        isleme.bitis_zamani = datetime.now(UTC)
        isleme.uretilen_kayit_sayisi = adet
        isleme.ozet_hash = ozet_hash_uret(sonuc)
        session.flush()

        return YazmaRaporu(
            yol_ozeti=yol_ozeti,
            sonuc=YazmaSonucu.YAZILDI,
            kaynak_dosya_id=dosya.id,
            kaynak_isleme_id=isleme.id,
            uretilen_kayit=adet,
        )


def kaynak_sayaclari(session: Session) -> dict[str, int]:
    """Kaynak zinciri satir sayaclarini dondur (G5/G6 kabul kaniti)."""

    return {
        "kaynak_dosya": session.scalar(select(func.count()).select_from(KaynakDosya)) or 0,
        "kaynak_isleme": session.scalar(select(func.count()).select_from(KaynakIsleme)) or 0,
        "belge_siniflandirma": session.scalar(select(func.count()).select_from(BelgeSiniflandirma))
        or 0,
        "kaynak_kayit": session.scalar(select(func.count()).select_from(KaynakKayit)) or 0,
        "kaynak_karantina": session.scalar(select(func.count()).select_from(KaynakKarantina)) or 0,
    }
