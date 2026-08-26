#!/usr/bin/env python3
"""Kaynak kanitindan domain projeksiyonu (gecis plani G5 ikinci asama).

Kanit zinciri once yazilir, domain sonra turetilir. Projeksiyon
idempotenttir: ikinci kosu SIFIR yeni domain satiri uretmelidir.

Rapor MASKELIDIR.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.v2.ice_aktarma.ekstre_projeksiyonu import (
    HesapEkstresiProjeksiyonu,
    ekstre_sayaclari,
)
from akilli_kasa.v2.ice_aktarma.hareket_projeksiyonu import (
    HareketProjeksiyonu,
    hareket_sayaclari,
)
from akilli_kasa.v2.ice_aktarma.kart_ekstresi_projeksiyonu import (
    KartEkstresiProjeksiyonu,
    kart_ekstresi_sayaclari,
)
from akilli_kasa.v2.ice_aktarma.kredi_projeksiyonu import (
    KrediProjeksiyonu,
    kredi_sayaclari,
)
from akilli_kasa.v2.ice_aktarma.projeksiyon import (
    BordroProjeksiyonu,
    domain_sayaclari,
)
from akilli_kasa.v2.ice_aktarma.urun_projeksiyonu import (
    UrunProjeksiyonu,
    urun_sayaclari,
)
from akilli_kasa.v2.ice_aktarma.yukumluluk_projeksiyonu import (
    YukumlulukProjeksiyonu,
    yukumluluk_sayaclari,
)
from akilli_kasa.v2.kimlik import Kullanici
from akilli_kasa.v2.oturum import v2_engine_olustur, v2_oturum_fabrikasi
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


def calistir(db_url: str) -> int:
    engine = v2_engine_olustur(db_url)
    fabrika = v2_oturum_fabrikasi(engine)

    with fabrika() as session:
        sistem_id = _sistem_kullanicisi(session)
        onceki = domain_sayaclari(session)
        onceki_urun = urun_sayaclari(session)
        onceki_hareket = hareket_sayaclari(session)
        onceki_ekstre = ekstre_sayaclari(session)
        onceki_kredi = kredi_sayaclari(session)
        onceki_yuk = yukumluluk_sayaclari(session)
        onceki_kart = kart_ekstresi_sayaclari(session)

    with fabrika() as session:
        rapor = BordroProjeksiyonu(sistem_kullanici_id=sistem_id).projele(session)
        session.commit()

    # Urun hareketten ONCE projelenir: her islem ayagi bir finansal
    # urune baglanmak zorundadir.
    with fabrika() as session:
        urun_raporu = UrunProjeksiyonu(sistem_kullanici_id=sistem_id).projele(session)
        session.commit()

    with fabrika() as session:
        hareket_raporu = HareketProjeksiyonu(sistem_kullanici_id=sistem_id).projele(session)
        session.commit()

    with fabrika() as session:
        ekstre_raporu = HesapEkstresiProjeksiyonu(sistem_kullanici_id=sistem_id).projele(session)
        session.commit()

    with fabrika() as session:
        kredi_raporu = KrediProjeksiyonu(sistem_kullanici_id=sistem_id).projele(session)
        session.commit()

    with fabrika() as session:
        kart_raporu = KartEkstresiProjeksiyonu(sistem_kullanici_id=sistem_id).projele(session)
        session.commit()

    # Yukumluluk kredi planindan turer; plan ONCE yazilmis olmali.
    with fabrika() as session:
        yuk_raporu = YukumlulukProjeksiyonu(sistem_kullanici_id=sistem_id).projele(session)
        session.commit()

    with fabrika() as session:
        sonraki = domain_sayaclari(session)
        sonraki_urun = urun_sayaclari(session)
        sonraki_hareket = hareket_sayaclari(session)
        sonraki_ekstre = ekstre_sayaclari(session)
        sonraki_kredi = kredi_sayaclari(session)
        sonraki_yuk = yukumluluk_sayaclari(session)
        sonraki_kart = kart_ekstresi_sayaclari(session)
    engine.dispose()

    print("=== BORDRO PROJEKSIYONU ===")
    for anahtar, adet in sorted(rapor.uretilen.items()):
        print(f"  uretilen {anahtar:20} {adet}")
    print(f"  zaten var donem            {rapor.zaten_var_donem}")
    print(f"  toplam okunamayan donem    {rapor.toplam_okunamayan_donem}")
    print(f"  atlanan kaynak kayit       {rapor.atlanan_kayit}")
    if rapor.toplam_okunamayan_donem:
        print()
        print("  NOT: Belgenin toplam satiri guvenilir okunamadigi icin bu")
        print("       donemler projelenmedi. Net maas UYDURULMADI; kalemler")
        print("       kaynak kaniti olarak yazilmis durumda ve kaybolmadi.")

    print()
    print("=== URUN PROJEKSIYONU ===")
    for anahtar, adet in sorted(urun_raporu.uretilen.items()):
        print(f"  uretilen {anahtar:20} {adet}")
    print(f"  zaten var                  {urun_raporu.zaten_var}")
    print(f"  urun uretmeyen dosya       {urun_raporu.urunsuz_dosya}")

    print()
    print("=== HAREKET PROJEKSIYONU ===")
    for anahtar, adet in sorted(hareket_raporu.uretilen.items()):
        print(f"  uretilen {anahtar:20} {adet}")
    print(f"  zaten var kaynak kayit     {hareket_raporu.zaten_var}")
    print(f"  urunu cozulemeyen kayit    {hareket_raporu.urunsuz_kayit}")
    print(f"  tutarsiz kayit             {hareket_raporu.tutarsiz_kayit}")
    print(f"  eskimis islem IPTAL        {hareket_raporu.iptal_edilen}")

    print()
    print("=== HESAP EKSTRESI PROJEKSIYONU ===")
    for anahtar, adet in sorted(ekstre_raporu.uretilen.items()):
        print(f"  uretilen {anahtar:24} {adet}")
    print(f"  zaten var                      {ekstre_raporu.zaten_var}")
    print(f"  bakiye zinciri kanitsiz/celiskili {ekstre_raporu.bakiyesiz_belge}")
    print(f"  donemi okunamayan belge        {ekstre_raporu.donemsiz_belge}")
    print(f"  hesabi cozulemeyen belge       {ekstre_raporu.hesapsiz_belge}")
    if ekstre_raporu.bakiyesiz_belge:
        print()
        print("  NOT: Bakiye zinciri kanitlanamayan ekstreler PROJELENMEDI.")
        print("       Acilis bakiyesi uydurulmadi; satirlar kaynak kaniti")
        print("       olarak yerinde duruyor ve kaybolmadi.")

    print()
    print("=== KREDI PROJEKSIYONU ===")
    for anahtar, adet in sorted(kredi_raporu.uretilen.items()):
        print(f"  uretilen {anahtar:24} {adet}")
    print(f"  zaten var                      {kredi_raporu.zaten_var}")
    print(f"  ozeti okunamayan belge         {kredi_raporu.ozetsiz_belge}")
    print(f"  urunu cozulemeyen belge        {kredi_raporu.urunsuz_belge}")

    print()
    print("=== KART EKSTRESI PROJEKSIYONU ===")
    for anahtar, adet in sorted(kart_raporu.uretilen.items()):
        print(f"  uretilen {anahtar:24} {adet}")
    print(f"  zaten var                      {kart_raporu.zaten_var}")
    print(f"  donemi cozulemeyen belge       {kart_raporu.donemsiz_belge}")
    print(f"  hesabi cozulemeyen belge       {kart_raporu.hesapsiz_belge}")
    print(f"  KART BELIRSIZ satir            {kart_raporu.kart_belirsiz_satir}")
    if kart_raporu.kart_belirsiz_satir:
        print()
        print("  NOT: Karti belirsiz satirlar, kart hamili kisi cozumlemesi")
        print("       MANUEL ONAY KAPISI oldugu icin boyle isaretlendi (V-B2).")
        print("       /api/v2/kart-adaylari ucu atanmayi bekleyen kartlari listeler.")

    print()
    print("=== YUKUMLULUK PROJEKSIYONU ===")
    for anahtar, adet in sorted(yuk_raporu.uretilen.items()):
        print(f"  uretilen {anahtar:24} {adet}")
    print(f"  zaten var                      {yuk_raporu.zaten_var}")
    print(f"  tutarsiz taksit                {yuk_raporu.tutarsiz_taksit}")

    print()
    print("=== DOMAIN SAYACLARI ===")
    yeni_toplam = 0
    for once, sonra in (
        (onceki, sonraki),
        (onceki_urun, sonraki_urun),
        (onceki_hareket, sonraki_hareket),
        (onceki_ekstre, sonraki_ekstre),
        (onceki_kredi, sonraki_kredi),
        (onceki_yuk, sonraki_yuk),
        (onceki_kart, sonraki_kart),
    ):
        for anahtar in sorted(sonra):
            artis = sonra[anahtar] - once[anahtar]
            yeni_toplam += artis
            print(f"  {anahtar:16} {sonra[anahtar]:6}  (+{artis})")

    print()
    print(f"Idempotency kontrolu: bu kosuda yeni domain satiri = {yeni_toplam}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--db-url", default=None)
    secenekler = ayristirici.parse_args(argv)
    db_url = secenekler.db_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(db_url)


if __name__ == "__main__":
    sys.exit(main())
