import zipfile
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Kredi
from akilli_kasa.kredi.halkbank import HalkbankKrediOzeti, HalkbankKrediOzetiServisi
from akilli_kasa.kredi.halkbank_excel import HalkbankKrediExcelServisi


def test_halkbank_kredi_ozeti_tekrar_aktarilmaz(tmp_path) -> None:
    kaynak = tmp_path / "sentetik.jpg"
    kaynak.write_bytes(b"sentetik")
    ozet = HalkbankKrediOzeti(
        referans_sonu="9999",
        acilis_tarihi=datetime(2026, 1, 1),
        bitis_tarihi=datetime(2027, 1, 1),
        kredi_tutari=Decimal("10000"),
        kalan_toplam_borc=Decimal("9000"),
        kapama_tutari=Decimal("8000"),
        faiz_orani=Decimal("3.50"),
        toplam_taksit=12,
        kalan_taksit=11,
        taksit_tutari=Decimal("1000"),
        sonraki_taksit_tarihi=datetime(2026, 2, 1),
        blokeli_tutar=Decimal("500"),
        bloke_cozulme_tarihi=datetime(2026, 3, 1),
    )
    engine = engine_olustur(f"sqlite:///{tmp_path / 'kredi.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        servis = HalkbankKrediOzetiServisi()
        _, ilk = servis.ice_aktar(session, ozet, [kaynak])
        _, ikinci = servis.ice_aktar(session, ozet, [kaynak])

        assert ilk is True and ikinci is False
        assert session.scalar(select(func.count()).select_from(Kredi)) == 1


def test_halkbank_kredi_excel_birlesik_finansman_maliyetini_ayri_tutar(tmp_path) -> None:
    yol = tmp_path / "sentetik-kredi.xlsx"
    strings = [
        "Hesap No",
        "Kredi Tutarı",
        "Kalan Taksit Toplamı",
        "Kalan Taksit Adedi",
        "Krediye Ait Faiz Oranı",
        "Toplam Taksit Adedi",
        "Kredi Kullandırım Tarihi",
        "Kredi Kapama Bakiyesi",
        "Taksit No",
        "Taksit Tarihi",
        "Taksit Tutarı",
        "Faiz+Vergi+Fon",
        "Toplam Taksit Tutarı",
        "Kalan Anapara Borç Bakiye",
        "9999",
        "10000",
        "1100",
        "1",
        "3.50",
        "2",
        "01.01.2026",
        "900",
        "2",
        "01.02.2026",
        "800",
        "300",
        "1100",
        "0",
    ]
    shared = "".join(f"<si><t>{x}</t></si>" for x in strings)
    ozet = "".join(f'<c r="{col}2" t="s"><v>{i}</v></c>' for i, col in enumerate("ABCDEFGH"))
    deger = "".join(f'<c r="{col}3" t="s"><v>{i}</v></c>' for i, col in enumerate("ABCDEFGH", 14))
    baslik = "".join(f'<c r="{col}4" t="s"><v>{i}</v></c>' for i, col in enumerate("ABCDEF", 8))
    taksit = "".join(f'<c r="{col}5" t="s"><v>{i}</v></c>' for i, col in enumerate("ABCDEF", 22))
    sheet = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData><row>{ozet}</row><row>{deger}</row><row>{baslik}</row>"
        f"<row>{taksit}</row></sheetData></worksheet>"
    )
    with zipfile.ZipFile(yol, "w") as arsiv:
        arsiv.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{shared}</sst>',
        )
        arsiv.writestr("xl/worksheets/sheet.xml", sheet)

    plan = HalkbankKrediExcelServisi().parse(yol)

    assert plan.kalan_taksit == 1
    assert plan.taksitler[0]["finansman_maliyeti"] == Decimal("300")
    assert plan.taksitler[0]["faiz"] == Decimal("0")
