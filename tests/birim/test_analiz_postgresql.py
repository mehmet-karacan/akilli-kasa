from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import _banka_dosyalari_postgresql
from akilli_kasa.db import hedef_modeller  # noqa: F401
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import Islem
from akilli_kasa.finansal_urun.models import FinansalUrun
from akilli_kasa.hareket_hedef.models import IslemAyagi
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum


def test_normalize_banka_dosyalari_hareket_ayagindan_kurum_ozeti_uretir(
    tmp_path: Path,
) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'target.db'}")
    Base.metadata.create_all(engine)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE VIEW rapor_islem_v AS "
                    "SELECT id AS islem_id, islem_zamani, NULL AS kategori_adi FROM islem"
                )
            )
        with Session(engine) as session:
            user = Kullanici(
                id=100,
                kullanici_adi="migration",
                gorunen_ad="Migration",
                kullanici_turu="SISTEM",
                durum="AKTIF",
                olusturan_kullanici_id=100,
            )
            session.add(user)
            session.flush()
            institution = Kurum(
                kurum_kodu="ORNEK_BANKA",
                kurum_turu="BANKA",
                durum="AKTIF",
                hukuki_unvan=None,
                kisa_ad="Ornek Banka",
                ulke_kodu="TR",
                swift_bic=None,
                aciklama=None,
                olusturan_kullanici_id=user.id,
                versiyon_no=1,
            )
            session.add(institution)
            session.flush()
            product = FinansalUrun(
                kurum_id=institution.id,
                kurum_birimi_id=None,
                ust_finansal_urun_id=None,
                urun_kodu="ORNEK_HESAP_0001",
                urun_turu="BANKA_HESABI",
                durum="AKTIF",
                detay_durumu="BEKLIYOR",
                acilis_tarihi=None,
                kapanis_tarihi=None,
                para_birimi="TRY",
                ad="Ornek vadesiz hesap",
                aciklama="Sentetik test hesabi",
                olusturan_kullanici_id=user.id,
                versiyon_no=1,
            )
            session.add(product)
            session.flush()
            transaction = Islem(
                tur="GIDER",
                islem_zamani=datetime(2026, 4, 1),
                tutar=Decimal("25.00"),
                para_birimi="TRY",
                aciklama="Sentetik gider",
                raporlama_disi=False,
                olusturan_kullanici_id=user.id,
            )
            session.add(transaction)
            session.flush()
            session.add_all(
                [
                    IslemAyagi(
                        islem_id=transaction.id,
                        finansal_urun_id=product.id,
                        kisi_borc_iliskisi_id=None,
                        sira_no=1,
                        ayak_turu="VARLIK",
                        yon="AZALIS",
                        tutar=transaction.tutar,
                        para_birimi="TRY",
                        aciklama=None,
                        olusturan_kullanici_id=user.id,
                    ),
                    IslemAyagi(
                        islem_id=transaction.id,
                        finansal_urun_id=None,
                        kisi_borc_iliskisi_id=None,
                        sira_no=2,
                        ayak_turu="GIDER_ETKISI",
                        yon="ARTIS",
                        tutar=transaction.tutar,
                        para_birimi="TRY",
                        aciklama=None,
                        olusturan_kullanici_id=user.id,
                    ),
                ]
            )
            session.commit()

            result = _banka_dosyalari_postgresql(
                session,
                2026,
                datetime(2026, 1, 1),
                datetime(2027, 1, 1),
            )

            assert result["yil"] == 2026
            assert result["en_erken_tarih"] == "2026-01-01"
            assert len(result["kurumlar"]) == 1
            institution_summary = result["kurumlar"][0]
            assert institution_summary["banka"] == "Ornek Banka"
            assert institution_summary["cikis"] == Decimal("25.00")
            assert institution_summary["giris"] == Decimal("0")
            assert institution_summary["transfer"] == Decimal("0")
            assert institution_summary["hesaplar"][0]["net_hareket"] == Decimal("-25.00")
            assert institution_summary["kartlar"] == []
            assert institution_summary["krediler"] == []
    finally:
        engine.dispose()
