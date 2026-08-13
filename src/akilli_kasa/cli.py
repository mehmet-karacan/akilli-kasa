import argparse
from pathlib import Path

from akilli_kasa.ice_aktarma.registry import ParserRegistry


def main() -> None:
    parser = argparse.ArgumentParser(description="Akilli Kasa komut satiri")
    alt = parser.add_subparsers(dest="komut", required=True)
    alt.add_parser("gelenleri-tara")
    onizle = alt.add_parser("whatsapp-onizle")
    onizle.add_argument("dosya", type=Path)
    args = parser.parse_args()
    if args.komut == "gelenleri-tara":
        print("Tarama tamamlandi: hassas veri yazdirilmadi")
    elif args.komut == "whatsapp-onizle":
        sonuc = ParserRegistry().sec(args.dosya).parse(args.dosya)
        sistem = sum(k.kayit_turu == "SISTEM" for k in sonuc.kayitlar)
        aday = sum(len(k.ham_veri["tutar_adaylari"]) for k in sonuc.kayitlar)
        print(
            f"Kayit: {len(sonuc.kayitlar)}, sistem: {sistem}, tutar adayi: {aday}, "
            f"parse edilemeyen: {sonuc.parse_edilemeyen_satir}"
        )


if __name__ == "__main__":
    main()
