#!/usr/bin/env python3
"""Gercek kaynak importu (gecis plani G5 / G6).

Her dosya TEK TRANSACTION icinde islenir (kural O-01): ya butun kanit
zinciri yazilir ya da hicbiri yazilmaz. Karantina da bir SONUCTUR ve
kaydedilir (kural O-02).

Ikinci kosu SIFIR yeni kayit uretmelidir (kapi G6). Ayni dosya + ayni
parser surumu farkli ozet uretirse import DURUR (determinizm ihlali).

Rapor MASKELIDIR: gercek dosya adi, tutar veya referans icermez.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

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
    ManifestKaydi,
    beklenen_envanter,
    envanter_farki,
    gercek_envanter,
    karsilastir,
    koku_tara,
    manifest_yukle,
)
from akilli_kasa.v2.ice_aktarma.registry import VARSAYILAN_REGISTRY, KayitHatasi
from akilli_kasa.v2.ice_aktarma.sozlesme import ParseSonucu
from akilli_kasa.v2.ice_aktarma.urun_referansi import referans_ozeti
from akilli_kasa.v2.ice_aktarma.yazici import (
    DeterminizmIhlali,
    KaynakKanitYazicisi,
    YazmaSonucu,
    kaynak_sayaclari,
)
from akilli_kasa.v2.kimlik import Kullanici
from akilli_kasa.v2.oturum import v2_engine_olustur, v2_oturum_fabrikasi
from akilli_kasa.v2.parserlar.kayit import parserlari_kaydet
from akilli_kasa.v2.seed import SISTEM_KULLANICI_ADI
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al


def _sistem_kullanicisi(session: Session) -> int:
    kullanici = session.scalar(
        select(Kullanici).where(Kullanici.kullanici_adi == SISTEM_KULLANICI_ADI)
    )
    if kullanici is None:
        raise SystemExit(
            "Sistem kullanicisi bulunamadi. Once seed calistirin:\n"
            "    uv run python scripts/v2_seed_uygula.py"
        )
    return kullanici.id


def _sayfalari_cikar(yol: Path, duzen_modu: bool) -> tuple[list[SayfaMetni], Ihlal | None]:
    for cikarici in (PdfSayfaCikarici(duzen_modu=duzen_modu), GorselCikarici()):
        if not cikarici.destekler_mi(yol):
            continue
        try:
            return cikarici.sayfalari_cikar(yol), None
        except OcrAraciEksik:
            raise
        except Exception as hata:  # noqa: BLE001 - belge hatalari karantinadir
            return [], Ihlal(
                kod=KarantinaKodu.KAYNAK_DOSYA_BOZUK,
                mesaj=f"Belge okunamadi: {type(hata).__name__}",
            )
    return [], None


def _dosyayi_isle(kok: Path, kayit: ManifestKaydi) -> tuple[ParseSonucu, str, str, str]:
    """Tek dosyayi cozumle; parse sonucunu, parser kimligini ve tam metni dondur.

    Tam metin PLATFORM katmaninin urun referans kanitini cikarmasi icin
    doner; parser'in kendi ciktisina karismaz.
    """

    if not kayit.finansal_mi:
        # Finans disi arsiv yalniz envanterlenir (kural A-06).
        if kayit.uzanti in {".rar", ".zip"}:
            arsiv_sonucu = arsiv_manifesti(kok / kayit.goreli_yol)
            if isinstance(arsiv_sonucu, Ihlal):
                return ParseSonucu(ihlaller=(arsiv_sonucu,)), "ArsivEnvanterleyici", "1.0", ""
        return ParseSonucu(), "FinansDisiSiniflandirici", "1.0", ""

    parser = VARSAYILAN_REGISTRY.parser_al(kayit.parser_profili)
    duzen_modu = bool(getattr(parser, "duzen_modu_gerekli", False))
    sayfalar, ihlal = _sayfalari_cikar(kok / kayit.goreli_yol, duzen_modu)
    if ihlal is not None:
        return ParseSonucu(ihlaller=(ihlal,)), parser.ad, parser.surum, ""

    sonuc = parser.parse(kok / kayit.goreli_yol, sayfalar)
    tam_metin = "\n".join(sayfa.metin for sayfa in sayfalar)

    try:
        validatorler = VARSAYILAN_REGISTRY.validatorleri_al(kayit.validatorler)
    except KayitHatasi as hata:
        return (
            ParseSonucu(
                ihlaller=(Ihlal(kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ, mesaj=str(hata)),)
            ),
            parser.ad,
            parser.surum,
            tam_metin,
        )

    ihlaller = list(sonuc.ihlaller)
    for validator in validatorler:
        ihlaller.extend(validator.dogrula(sonuc).ihlaller)
    if ihlaller:
        return ParseSonucu(ihlaller=tuple(ihlaller)), parser.ad, parser.surum, tam_metin
    return sonuc, parser.ad, parser.surum, tam_metin


def calistir(kok: Path, manifest_yolu: Path, db_url: str) -> int:
    manifest = manifest_yukle(manifest_yolu)
    taranan = koku_tara(kok)

    farklar = envanter_farki(beklenen_envanter(manifest_yolu), gercek_envanter(taranan))
    if farklar:
        print("ENVANTER FARKI VAR; hicbir veri islemi yapilamaz (G3.4):", farklar)
        return 1

    karsilastirma = karsilastir(manifest, taranan)
    if not karsilastirma.gecerli:
        print("MANIFEST KAPISI KAPALI (G3.4):", karsilastirma.ozet())
        return 1

    parserlari_kaydet(VARSAYILAN_REGISTRY, datetime.now(UTC))
    engine = v2_engine_olustur(db_url)
    fabrika = v2_oturum_fabrikasi(engine)

    with fabrika() as session:
        sistem_id = _sistem_kullanicisi(session)
        onceki = kaynak_sayaclari(session)

    yazici = KaynakKanitYazicisi(sistem_kullanici_id=sistem_id)
    sayaclar: Counter[str] = Counter()
    karantina_kodlari: Counter[str] = Counter()

    for kayit in manifest:
        sonuc, parser_adi, parser_surumu, tam_metin = _dosyayi_isle(kok, kayit)
        # Urun referans kaniti PLATFORM katmanindadir: bir IBAN ya da
        # kart son dordu her belge ailesinde ayni urunu isaret eder.
        ek_ozet = referans_ozeti(tam_metin, parser_adi) if tam_metin else None
        if sonuc.ihlaller:
            karantina_kodlari[sonuc.ihlaller[0].kod.value] += 1

        # Kural O-01 - Her dosya TEK TRANSACTION.
        with fabrika() as session:
            try:
                rapor = yazici.yaz(
                    session,
                    kayit,
                    sonuc,
                    parser_adi=parser_adi,
                    parser_surumu=parser_surumu,
                    ek_ozet=ek_ozet,
                )
                session.commit()
            except DeterminizmIhlali as hata:
                session.rollback()
                print(f"\nDETERMINIZM IHLALI - import durdu:\n  {hata}")
                engine.dispose()
                return 2
            except Exception:
                session.rollback()
                raise
        sayaclar[rapor.sonuc.value] += 1

    with fabrika() as session:
        sonraki = kaynak_sayaclari(session)
    engine.dispose()

    print("=== IMPORT SONUCU ===")
    for durum in (YazmaSonucu.YAZILDI, YazmaSonucu.KARANTINA, YazmaSonucu.ZATEN_VAR):
        print(f"  {durum.value:16} {sayaclar[durum.value]}")

    print()
    print("=== KAYNAK ZINCIRI SAYACLARI ===")
    yeni_toplam = 0
    for anahtar in sorted(sonraki):
        artis = sonraki[anahtar] - onceki[anahtar]
        yeni_toplam += artis
        print(f"  {anahtar:22} {sonraki[anahtar]:6}  (+{artis})")

    print()
    print("=== KARANTINA KODLARI ===")
    if karantina_kodlari:
        for kod, adet in sorted(karantina_kodlari.items()):
            print(f"  {kod:32} {adet}")
    else:
        print("  (yok)")

    print()
    print(f"G6 ikinci kosu kontrolu: bu kosuda yeni satir = {yeni_toplam}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--kok", type=Path, required=True)
    ayristirici.add_argument("--manifest", type=Path, required=True)
    ayristirici.add_argument("--db-url", default=None)
    secenekler = ayristirici.parse_args(argv)
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(secenekler.kok, secenekler.manifest, db_url)


if __name__ == "__main__":
    sys.exit(main())
