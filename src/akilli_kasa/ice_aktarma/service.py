import hashlib
import mimetypes
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import KaynakDosya, KaynakKayit
from akilli_kasa.ice_aktarma.registry import ParserRegistry


def dosya_sha256(yol: Path) -> str:
    ozet = hashlib.sha256()
    with yol.open("rb") as dosya:
        for parca in iter(lambda: dosya.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()


class IceAktarmaServisi:
    """Dosyalari tek DB transaction'inda ve hash tabanli idempotent ice aktarir."""

    def __init__(self, session: Session, registry: ParserRegistry | None = None) -> None:
        self.session = session
        self.registry = registry or ParserRegistry()

    def ice_aktar(self, yol: Path, yeniden_isle: bool = False) -> tuple[KaynakDosya, bool]:
        sha256 = dosya_sha256(yol)
        mevcut = self.session.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == sha256))
        if mevcut and mevcut.durum in {"TAMAMLANDI", "KARANTINA"} and not yeniden_isle:
            return mevcut, False
        parser = self.registry.sec(yol)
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
            if mevcut:
                self.session.query(KaynakKayit).filter_by(kaynak_dosya_id=kaynak.id).delete()
                self.session.flush()
            sonuc = parser.parse(yol)
            mevcut_parmak_izleri = {
                (x.ham_veri.get("banka"), x.ham_veri.get("parmak_izi"))
                for x in self.session.scalars(
                    select(KaynakKayit).where(KaynakKayit.kaynak_dosya_id != kaynak.id)
                )
                if x.ham_veri.get("parmak_izi")
            }
            kayitlar = [
                k
                for k in sonuc.kayitlar
                if not k.ham_veri.get("parmak_izi")
                or (k.ham_veri.get("banka"), k.ham_veri["parmak_izi"]) not in mevcut_parmak_izleri
            ]
            self.session.add_all(
                [
                    KaynakKayit(
                        kaynak_dosya_id=kaynak.id,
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
            hatali.durum = "HATALI"
            hatali.hata_ozeti = type(exc).__name__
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
