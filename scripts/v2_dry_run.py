#!/usr/bin/env python3
"""Ozel manifest dry-run'i calistir (gecis plani G3).

HICBIR SEY YAZILMAZ. Yazmasizlik transaction geri alinarak DEGIL,
veritabanina hic dokunulmayarak saglanir (kural G3.9).

Rapor MASKELIDIR: gercek dosya adi, tutar veya referans icermez.

Kullanim:
    uv run python scripts/v2_dry_run.py \\
        --kok /yerel/kaynak/koku \\
        --manifest /yerel/katalog.json
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from akilli_kasa.v2.ice_aktarma.cikarici import OcrAraciEksik
from akilli_kasa.v2.ice_aktarma.manifest import (
    beklenen_envanter,
    envanter_farki,
    gercek_envanter,
    karsilastir,
    koku_tara,
    manifest_yukle,
)
from akilli_kasa.v2.ice_aktarma.orkestrator import (
    ImportOrkestratoru,
    ManifestKapisiKapali,
    rapor_metni,
)
from akilli_kasa.v2.ice_aktarma.registry import VARSAYILAN_REGISTRY
from akilli_kasa.v2.parserlar.kayit import parserlari_kaydet


def calistir(kok: Path, manifest_yolu: Path) -> int:
    manifest = manifest_yukle(manifest_yolu)
    taranan = koku_tara(kok)

    print("=== Envanter dogrulamasi (G3.1 - G3.3) ===")
    farklar = envanter_farki(beklenen_envanter(manifest_yolu), gercek_envanter(taranan))
    if farklar:
        print("  ENVANTER FARKI VAR; hicbir veri islemi yapilamaz (G3.4):")
        for anahtar, aciklama in farklar.items():
            print(f"    {anahtar}: {aciklama}")
        return 1
    print(f"  fark yok ({len(taranan)} dosya)")

    karsilastirma = karsilastir(manifest, taranan)
    print()
    print("=== Manifest karsilastirmasi ===")
    for anahtar, adet in karsilastirma.ozet().items():
        print(f"  {anahtar:18} {adet}")

    if not karsilastirma.gecerli:
        print()
        print("  MANIFEST KAPISI KAPALI (G3.4)")
        return 1

    # Ekran goruntusu snapshot'lari belgede tarih tasimadiginda gozlem
    # zamanini ICE_AKTARMA_BAGLAMI olarak bu andan alir (kural V-S1).
    parserlari_kaydet(VARSAYILAN_REGISTRY, datetime.now(UTC))
    orkestrator = ImportOrkestratoru(kok=kok, registry=VARSAYILAN_REGISTRY)
    try:
        rapor = orkestrator.dry_run(manifest, karsilastirma)
    except ManifestKapisiKapali as hata:
        print(f"\n  {hata}")
        return 1
    except OcrAraciEksik as hata:
        # Ortam hatasi belge hatasi gibi raporlanmaz.
        print(f"\n  ORTAM EKSIGI:\n{hata}")
        return 2

    print()
    print(rapor_metni(rapor))

    if rapor.parser_bekleyen:
        print()
        print(
            f"  Not: {rapor.parser_bekleyen} dosya icin kuruma ozel parser henuz "
            "kayitli degil (Faz D kapsami)."
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--kok", type=Path, required=True)
    ayristirici.add_argument("--manifest", type=Path, required=True)
    secenekler = ayristirici.parse_args(argv)
    return calistir(secenekler.kok, secenekler.manifest)


if __name__ == "__main__":
    sys.exit(main())
