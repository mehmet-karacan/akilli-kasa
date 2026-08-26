"""Import orkestratoru (import sozlesmesi bolum 11, 12).

Baglayici kurallar:

    O-01  Bir kaynak dosyanin islenmesi TEK transaction'dir. Kismi yazma
          yoktur: ya butun kaynak_kayit + domain sonuclari yazilir ya da
          hicbiri yazilmaz.
    O-02  Karantina da bir SONUCTUR: kaynak_dosya, kaynak_isleme ve
          kaynak_karantina yazilir, domain sonucu yazilmaz.
    O-03  Dosyalar arasi sira BELIRLENMISTIR ve deterministiktir.
    O-04  Mutabakat butun kaynaklar islendikten SONRA ayri asamada calisir.
    O-05  Orkestrator disinda hicbir modul commit yapmaz (kural P-11).
    O-06  Dry-run butun dogrulamalari calistirir, HICBIR SEY YAZMAZ.

Idempotency dort katmanlidir (import sozlesmesi bolum 7):

    1. kaynak_dosya.sha256 tekilligi
    2. (dosya, isleyici, surum, deneme) tekilligi
    3. kaynak_isleme.ozet_hash determinizm kaniti
    4. belgeler arasi mutabakat (bu katman SHA-256 ile cozulemez)
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2.ice_aktarma.arsiv import arsiv_manifesti
from akilli_kasa.v2.ice_aktarma.cikarici import (
    GorselCikarici,
    OcrAraciEksik,
    PdfSayfaCikarici,
    SayfaMetni,
)
from akilli_kasa.v2.ice_aktarma.karantina import Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.manifest import (
    ManifestKarsilastirmasi,
    ManifestKaydi,
)
from akilli_kasa.v2.ice_aktarma.registry import IceAktarmaRegistry, KayitHatasi
from akilli_kasa.v2.ice_aktarma.sozlesme import ParseSonucu
from akilli_kasa.v2.kaynak import KaynakDosya

#: O-03: dosyalar arasi deterministik isleme sirasi.
#: Urun ve referans kanitlari once gelmelidir; sonraki belgeler bunlara
#: cozumlenir.
AILE_SIRASI: Final[tuple[str, ...]] = (
    "BANKA_HESAP_EKSTRESI_PDF",
    "BANKA_HESAP_DURUM_GORUNTUSU",
    "KART_EKSTRESI_PDF",
    "KART_DONEM_ICI_HAREKETLER_PDF",
    "KART_TAKSIT_GORUNTUSU",
    "KART_DURUM_GORUNTUSU",
    "KREDI_ODEME_PLANI_XLSX",
    "KREDI_DURUM_GORUNTUSU",
    "KISI_BORCU_GORSEL_KANITI",
    "BORDRO_PDF",
    "UCRET_ARTISI_BILDIRIMI_PDF",
    "PRIM_OZEL_ODUL_BILDIRIMI_PDF",
    "TOPLU_FINANSAL_DURUM_GORUNTUSU",
    "CALISMA_GOREV_LISTESI_XLS",
    "CALISMA_ICAP_ARSIVI_RAR",
)


class DosyaSonucu(StrEnum):
    """Tek bir dosyanin isleme sonucu."""

    ISLENDI = "ISLENDI"
    ATLANDI = "ATLANDI"
    KARANTINA = "KARANTINA"
    PARSER_YOK = "PARSER_YOK"
    ZATEN_VAR = "ZATEN_VAR"


@dataclass(frozen=True, slots=True)
class DosyaRaporu:
    """Tek dosyanin maskeli isleme raporu.

    Gercek dosya adi TASINMAZ; manifest yol ozeti kullanilir (kural R-03).
    """

    yol_ozeti: str
    belge_ailesi: str
    parser_profili: str
    sonuc: DosyaSonucu
    uretilen_satir: int = 0
    ihlaller: tuple[Ihlal, ...] = field(default=())

    @property
    def karantina_kodlari(self) -> tuple[str, ...]:
        return tuple(ihlal.kod.value for ihlal in self.ihlaller)


@dataclass(frozen=True, slots=True)
class KapsamRaporu:
    """Import kapsam raporu (import sozlesmesi bolum 12).

    Rapor MASKELIDIR: gercek dosya adi, tutar veya referans ICERMEZ.
    """

    manifest_dosya_sayisi: int
    dosya_raporlari: tuple[DosyaRaporu, ...] = field(default=())
    manifest_karsilastirmasi: ManifestKarsilastirmasi | None = None
    dry_run: bool = True

    def _sayac(self, sonuc: DosyaSonucu) -> int:
        return sum(1 for rapor in self.dosya_raporlari if rapor.sonuc is sonuc)

    @property
    def islenen_dosya(self) -> int:
        return self._sayac(DosyaSonucu.ISLENDI)

    @property
    def atlanan_dosya(self) -> int:
        return self._sayac(DosyaSonucu.ATLANDI)

    @property
    def karantina_dosya(self) -> int:
        return self._sayac(DosyaSonucu.KARANTINA)

    @property
    def parser_bekleyen(self) -> int:
        return self._sayac(DosyaSonucu.PARSER_YOK)

    @property
    def zaten_var(self) -> int:
        return self._sayac(DosyaSonucu.ZATEN_VAR)

    @property
    def uretilen_kaynak_kayit(self) -> int:
        return sum(rapor.uretilen_satir for rapor in self.dosya_raporlari)

    def aile_kapsami(self) -> dict[str, dict[str, int]]:
        """Belge ailesi bazli beklenen/islenen/atlanan dagilimi."""

        kapsam: dict[str, dict[str, int]] = {}
        for rapor in self.dosya_raporlari:
            hane = kapsam.setdefault(
                rapor.belge_ailesi,
                {"beklenen": 0, "islenen": 0, "atlanan": 0, "karantina": 0, "parser_yok": 0},
            )
            hane["beklenen"] += 1
            if rapor.sonuc is DosyaSonucu.ISLENDI:
                hane["islenen"] += 1
            elif rapor.sonuc is DosyaSonucu.ATLANDI:
                hane["atlanan"] += 1
            elif rapor.sonuc is DosyaSonucu.KARANTINA:
                hane["karantina"] += 1
            elif rapor.sonuc is DosyaSonucu.PARSER_YOK:
                hane["parser_yok"] += 1
        return kapsam

    def ihlal_sayaclari(self) -> dict[str, int]:
        sayaclar: dict[str, int] = {}
        for rapor in self.dosya_raporlari:
            for kod in rapor.karantina_kodlari:
                sayaclar[kod] = sayaclar.get(kod, 0) + 1
        return sayaclar

    def ozet(self) -> dict[str, int]:
        return {
            "manifest_dosya_sayisi": self.manifest_dosya_sayisi,
            "islenen_dosya": self.islenen_dosya,
            "atlanan_dosya": self.atlanan_dosya,
            "karantina_dosya": self.karantina_dosya,
            "parser_bekleyen": self.parser_bekleyen,
            "zaten_var": self.zaten_var,
            "uretilen_kaynak_kayit": self.uretilen_kaynak_kayit,
        }


def ozet_hash_uret(sonuc: ParseSonucu) -> str:
    """Parse sonucunun deterministik ozetini uret (idempotency katman 3).

    Ayni dosya + ayni parser surumu AYNI ozeti uretmelidir; farkli ozet
    determinizm ihlalidir ve import'u durdurur (G6).
    """

    ozet = hashlib.sha256()
    for satir in sonuc.satirlar:
        ozet.update(
            "\x1f".join(
                [
                    str(satir.sira_no),
                    str(satir.sayfa_no or ""),
                    satir.kayit_turu,
                    satir.ham_metin,
                    str(satir.tutar or ""),
                    satir.para_birimi or "",
                    str(satir.islem_tarihi or ""),
                ]
            ).encode()
        )
        ozet.update(b"\x1e")
    return ozet.hexdigest()


class ManifestKapisiKapali(RuntimeError):
    """G3.4 - Manifest farki varsa hicbir veri islemi yapilamaz."""


@dataclass(slots=True)
class ImportOrkestratoru:
    """Butun ice aktarma zincirini tek islem sinirinda yurutur.

    Parser'lar commit ETMEZ; islem sinirini yalniz bu sinif yonetir
    (kurallar O-05, P-11).
    """

    kok: Path
    registry: IceAktarmaRegistry

    def _cikarici_sec(
        self, yol: Path, duzen_modu: bool = False
    ) -> PdfSayfaCikarici | GorselCikarici | None:
        """Dosya turune uygun cikariciyi sec.

        Bazi parser'lar (bordro, ucret bildirimi) coklu kolonlu belge
        okur ve DUZEN MODU gerektirir; aksi halde etiket-deger eslesmesi
        kaybolur.
        """

        for cikarici in (PdfSayfaCikarici(duzen_modu=duzen_modu), GorselCikarici()):
            if cikarici.destekler_mi(yol):
                return cikarici
        return None

    def _sayfalari_cikar(
        self, yol: Path, duzen_modu: bool = False
    ) -> tuple[list[SayfaMetni], Ihlal | None]:
        cikarici = self._cikarici_sec(yol, duzen_modu)
        if cikarici is None:
            return [], None
        try:
            return cikarici.sayfalari_cikar(yol), None
        except OcrAraciEksik:
            # Ortam hatasi belge basina karantinaya CEVRILMEZ; yukari cikar
            # ve import'u durdurur.
            raise
        except Exception as hata:  # noqa: BLE001 - diger cikarim hatalari karantinadir
            return [], Ihlal(
                kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK,
                mesaj=f"Belge okunamadi: {type(hata).__name__}",
            )

    def _sirala(self, manifest: list[ManifestKaydi]) -> list[ManifestKaydi]:
        """O-03 - Deterministik isleme sirasi."""

        def anahtar(kayit: ManifestKaydi) -> tuple[int, str]:
            try:
                sira = AILE_SIRASI.index(kayit.belge_ailesi)
            except ValueError:
                sira = len(AILE_SIRASI)
            return (sira, kayit.goreli_yol)

        return sorted(manifest, key=anahtar)

    def _dosyayi_incele(self, kayit: ManifestKaydi) -> DosyaRaporu:
        """Tek dosyayi cozumle. HICBIR YAZMA YAPMAZ."""

        yol_ozeti = hashlib.sha256(kayit.goreli_yol.encode()).hexdigest()[:12]

        def _rapor(
            sonuc: DosyaSonucu,
            *,
            uretilen_satir: int = 0,
            ihlaller: tuple[Ihlal, ...] = (),
        ) -> DosyaRaporu:
            return DosyaRaporu(
                yol_ozeti=yol_ozeti,
                belge_ailesi=kayit.belge_ailesi,
                parser_profili=kayit.parser_profili,
                sonuc=sonuc,
                uretilen_satir=uretilen_satir,
                ihlaller=ihlaller,
            )

        # Finans disi belgeler canonical akista yer almaz; envanterlenir.
        if not kayit.finansal_mi:
            if kayit.uzanti in {".rar", ".zip"}:
                arsiv_sonucu = arsiv_manifesti(self.kok / kayit.goreli_yol)
                if isinstance(arsiv_sonucu, Ihlal):
                    return _rapor(DosyaSonucu.KARANTINA, ihlaller=(arsiv_sonucu,))
            return _rapor(DosyaSonucu.ATLANDI)

        try:
            parser = self.registry.parser_al(kayit.parser_profili)
        except KayitHatasi:
            # Faz D henuz bu parser'i saglamadi. Bu bir HATA DEGIL,
            # kapsam raporunda gorunur bir eksikliktir.
            return _rapor(DosyaSonucu.PARSER_YOK)

        yol = self.kok / kayit.goreli_yol
        duzen_modu = bool(getattr(parser, "duzen_modu_gerekli", False))
        sayfalar, cikarim_ihlali = self._sayfalari_cikar(yol, duzen_modu)
        if cikarim_ihlali is not None:
            return _rapor(DosyaSonucu.KARANTINA, ihlaller=(cikarim_ihlali,))

        parse_sonucu = parser.parse(yol, sayfalar)
        ihlaller = list(parse_sonucu.ihlaller)

        # Kural P-05: manifestin bildirdigi validatorler ATLANAMAZ.
        try:
            validatorler = self.registry.validatorleri_al(kayit.validatorler)
        except KayitHatasi as hata:
            return _rapor(
                DosyaSonucu.KARANTINA,
                ihlaller=(Ihlal(kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ, mesaj=str(hata)),),
            )

        for validator in validatorler:
            ihlaller.extend(validator.dogrula(parse_sonucu).ihlaller)

        if ihlaller:
            return _rapor(DosyaSonucu.KARANTINA, ihlaller=tuple(ihlaller))

        return _rapor(DosyaSonucu.ISLENDI, uretilen_satir=len(parse_sonucu.satirlar))

    def dry_run(
        self,
        manifest: list[ManifestKaydi],
        karsilastirma: ManifestKarsilastirmasi,
    ) -> KapsamRaporu:
        """O-06 / G3 - Butun dogrulamalari calistir, HICBIR SEY YAZMA.

        Yazmasizlik transaction'i geri alarak DEGIL, veritabanina hic
        dokunmayarak saglanir (kural G3.9).
        """

        if not karsilastirma.gecerli:
            raise ManifestKapisiKapali(
                "Manifest farki var; hicbir veri islemi yapilamaz (G3.4). "
                f"Ozet: {karsilastirma.ozet()}"
            )

        raporlar = [self._dosyayi_incele(kayit) for kayit in self._sirala(manifest)]
        return KapsamRaporu(
            manifest_dosya_sayisi=len(manifest),
            dosya_raporlari=tuple(raporlar),
            manifest_karsilastirmasi=karsilastirma,
            dry_run=True,
        )

    def zaten_islenmis_mi(self, session: Session, sha256: str) -> bool:
        """Idempotency katman 1 - Ayni icerik ikinci kez kaydedilmez."""

        return (
            session.scalar(select(KaynakDosya.id).where(KaynakDosya.sha256 == sha256)) is not None
        )


def rapor_metni(rapor: KapsamRaporu) -> str:
    """Kapsam raporunu maskeli metin olarak bicimlendir."""

    satirlar = [
        "IMPORT KAPSAM RAPORU" + ("  (DRY-RUN - yazma yok)" if rapor.dry_run else ""),
        f"  uretim zamani: {datetime.now(UTC).isoformat(timespec='seconds')}",
        "",
    ]
    for anahtar, deger in rapor.ozet().items():
        satirlar.append(f"  {anahtar:24} {deger}")

    satirlar.extend(["", "  Belge ailesi kapsami:"])
    for aile, hane in sorted(rapor.aile_kapsami().items()):
        satirlar.append(
            f"    {aile:34} beklenen={hane['beklenen']:3} islenen={hane['islenen']:3} "
            f"atlanan={hane['atlanan']:3} karantina={hane['karantina']:3} "
            f"parser_yok={hane['parser_yok']:3}"
        )

    ihlaller = rapor.ihlal_sayaclari()
    satirlar.extend(["", "  Ihlal sayaclari:"])
    if ihlaller:
        for kod, adet in sorted(ihlaller.items()):
            satirlar.append(f"    {kod:32} {adet}")
    else:
        satirlar.append("    (yok)")

    return "\n".join(satirlar)
