import hashlib
import mimetypes
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import KaynakDosya, KaynakIsleme, KaynakKayit
from akilli_kasa.ice_aktarma.registry import ParserRegistry


def dosya_sha256(yol: Path) -> str:
    ozet = hashlib.sha256()
    with yol.open("rb") as dosya:
        for parca in iter(lambda: dosya.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()


class IceAktarmaServisi:
    """Dosyalari tek DB transaction'inda ve hash tabanli idempotent ice aktarir."""

    def __init__(
        self,
        session: Session,
        registry: ParserRegistry | None = None,
        *,
        olusturan_kullanici_id: int | None = None,
    ) -> None:
        self.session = session
        self.registry = registry or ParserRegistry()
        self.olusturan_kullanici_id = olusturan_kullanici_id

    def _yeni_isleme(
        self,
        kaynak: KaynakDosya,
        *,
        parser_adi: str,
        parser_surumu: str,
        baslama_zamani: datetime,
    ) -> KaynakIsleme:
        onceki = self.session.scalar(
            select(KaynakIsleme)
            .where(KaynakIsleme.kaynak_dosya_id == kaynak.id)
            .order_by(KaynakIsleme.deneme_no.desc(), KaynakIsleme.id.desc())
            .limit(1)
        )
        deneme_no = self.session.scalar(
            select(func.coalesce(func.max(KaynakIsleme.deneme_no), 0)).where(
                KaynakIsleme.kaynak_dosya_id == kaynak.id,
                KaynakIsleme.isleyici_adi == parser_adi,
                KaynakIsleme.isleyici_surumu == parser_surumu,
            )
        )
        isleme = KaynakIsleme(
            kaynak_dosya_id=kaynak.id,
            onceki_isleme_id=onceki.id if onceki else None,
            isleyici_adi=parser_adi,
            isleyici_surumu=parser_surumu,
            deneme_no=int(deneme_no or 0) + 1,
            calistirici_turu="UYGULAMA",
            durum="BASLADI",
            baslama_zamani=baslama_zamani,
            olusturan_kullanici_id=self.olusturan_kullanici_id,
        )
        self.session.add(isleme)
        self.session.flush()
        return isleme

    @staticmethod
    def _ayni_ham_kayit(mevcut: KaynakKayit, yeni) -> bool:
        return all(
            (
                mevcut.ham_metin == yeni.ham_metin,
                mevcut.ham_veri == yeni.ham_veri,
                mevcut.islem_zamani == yeni.islem_zamani,
                mevcut.tutar == yeni.tutar,
                mevcut.para_birimi == yeni.para_birimi,
                mevcut.aciklama == yeni.aciklama,
                mevcut.gonderen == yeni.gonderen,
                mevcut.kaynak_hesap_referansi == yeni.kaynak_hesap_referansi,
                mevcut.kayit_turu == yeni.kayit_turu,
            )
        )

    def ice_aktar(self, yol: Path, yeniden_isle: bool = False) -> tuple[KaynakDosya, bool]:
        sha256 = dosya_sha256(yol)
        mevcut = self.session.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == sha256))
        if mevcut and mevcut.durum in {"TAMAMLANDI", "KARANTINA"} and not yeniden_isle:
            return mevcut, False
        parser = self.registry.sec(yol)
        baslama_zamani = datetime.now().astimezone()
        kaynak = mevcut or KaynakDosya(
            sha256=sha256,
            orijinal_ad=yol.name,
            saklanan_yol=str(yol),
            kaynak_turu=parser.ad,
            mime_turu=mimetypes.guess_type(yol)[0],
            boyut_bayt=yol.stat().st_size,
        )
        self.session.add(kaynak)
        try:
            kaynak.durum = "ISLENIYOR"
            kaynak.parser_adi = parser.ad
            kaynak.parser_surumu = parser.surum
            self.session.flush()
            isleme = self._yeni_isleme(
                kaynak,
                parser_adi=parser.ad,
                parser_surumu=parser.surum,
                baslama_zamani=baslama_zamani,
            )
            sonuc = parser.parse(yol)
            mevcut_kayitlar = {
                kayit.sira_no: kayit
                for kayit in self.session.scalars(
                    select(KaynakKayit).where(KaynakKayit.kaynak_dosya_id == kaynak.id)
                )
            }
            for kayit in sonuc.kayitlar:
                eski = mevcut_kayitlar.get(kayit.sira_no)
                if eski is not None and not self._ayni_ham_kayit(eski, kayit):
                    raise ValueError("Degisen kaynak satiri yeni belge revizyonu gerektirir")
            kayitlar = [k for k in sonuc.kayitlar if k.sira_no not in mevcut_kayitlar]
            self.session.add_all(
                [
                    KaynakKayit(
                        kaynak_dosya_id=kaynak.id,
                        kaynak_isleme_id=isleme.id,
                        sira_no=k.sira_no,
                        ham_metin=k.ham_metin,
                        ham_veri=k.ham_veri,
                        islem_zamani=k.islem_zamani,
                        tutar=k.tutar,
                        para_birimi=k.para_birimi,
                        aciklama=k.aciklama,
                        gonderen=k.gonderen,
                        kaynak_hesap_referansi=k.kaynak_hesap_referansi,
                        kayit_turu=k.kayit_turu,
                    )
                    for k in kayitlar
                ]
            )
            tarihsiz_aday_sayisi = sum(
                1
                for kayit in kayitlar
                if kayit.tutar and kayit.tutar > 0 and not kayit.islem_zamani
            )
            kaynak.durum = "KARANTINA" if tarihsiz_aday_sayisi else "TAMAMLANDI"
            kaynak.islenme_zamani = datetime.now().astimezone()
            kaynak.hata_ozeti = "FINANSAL_ADAY_TARIHI_EKSIK" if tarihsiz_aday_sayisi else None
            isleme.durum = kaynak.durum
            isleme.bitis_zamani = kaynak.islenme_zamani
            isleme.hata_kodu = kaynak.hata_ozeti
            isleme.hata_ozeti = kaynak.hata_ozeti
            self.session.commit()
            return kaynak, True
        except Exception as exc:
            self.session.rollback()
            hatali = self.session.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == sha256))
            if not hatali:
                hatali = KaynakDosya(
                    sha256=sha256,
                    orijinal_ad=yol.name,
                    saklanan_yol=str(yol),
                    kaynak_turu=parser.ad,
                    mime_turu=mimetypes.guess_type(yol)[0],
                    boyut_bayt=yol.stat().st_size,
                    parser_adi=parser.ad,
                    parser_surumu=parser.surum,
                )
                self.session.add(hatali)
                self.session.flush()
            hatali.durum = "HATALI"
            hatali.hata_ozeti = type(exc).__name__
            isleme = self._yeni_isleme(
                hatali,
                parser_adi=parser.ad,
                parser_surumu=parser.surum,
                baslama_zamani=baslama_zamani,
            )
            isleme.durum = "BASARISIZ"
            isleme.bitis_zamani = datetime.now().astimezone()
            isleme.hata_kodu = type(exc).__name__
            isleme.hata_ozeti = type(exc).__name__
            self.session.commit()
            raise

    def dizin_tara(self, dizin: Path) -> dict[str, int]:
        sonuc = {"bulunan": 0, "islenen": 0, "karantina": 0, "atlanan": 0, "hatali": 0}
        for yol in sorted(x for x in dizin.iterdir() if x.is_file() and x.name != ".gitkeep"):
            sonuc["bulunan"] += 1
            try:
                kaynak, islendi = self.ice_aktar(yol)
                anahtar = "karantina" if kaynak.durum == "KARANTINA" else "islenen"
                sonuc[anahtar if islendi else "atlanan"] += 1
            except (ValueError, OSError):
                sonuc["hatali"] += 1
        return sonuc
