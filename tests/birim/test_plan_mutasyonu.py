from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.mutabakat_hedef.models import KategoriTanimi
from akilli_kasa.mutasyon.plan import plan_olustur
from akilli_kasa.planlama.service import _normalize_plan_durumu


def test_plan_mutasyonu_normalize_kategori_ve_audit_kimligi_yazar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'plan-mutasyonu.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator = Kullanici(
                id=100,
                kullanici_adi="local-owner",
                gorunen_ad="Yerel Kasa Sahibi",
                kullanici_turu="SISTEM",
                durum="AKTIF",
                olusturan_kullanici_id=100,
            )
            session.add(creator)
            session.flush()
            category = KategoriTanimi(
                kategori_kodu="GIDER_TEST",
                tur="GIDER",
                ad="Test",
                sira_no=1,
                aktif_mi=True,
                olusturan_kullanici_id=creator.id,
                versiyon_no=1,
            )
            session.add(category)
            session.flush()

            row = plan_olustur(
                session,
                ad="  Aylik Test  ",
                donem="2026-08",
                hedef_tutar=Decimal("100.00"),
                para_birimi="try",
                kategori_tanimi_id=category.id,
                olusturan_kullanici_id=creator.id,
            )
            session.commit()

            assert row.ad == "Aylik Test"
            assert row.kategori_id is None
            assert row.kategori_tanimi_id == category.id
            assert row.para_birimi == "TRY"
            assert row.uuid is not None
            assert row.olusturan_kullanici_id == creator.id
            assert row.versiyon_no == 1

            with pytest.raises(ValueError, match="zaten mevcut"):
                plan_olustur(
                    session,
                    ad="aylik test",
                    donem="2026-08",
                    hedef_tutar=Decimal("200.00"),
                    para_birimi="TRY",
                    kategori_tanimi_id=category.id,
                    olusturan_kullanici_id=creator.id,
                )

            kategorisiz = plan_olustur(
                session,
                ad="Kategorisiz Plan",
                donem="2026-08",
                hedef_tutar=Decimal("50.00"),
                para_birimi="TRY",
                kategori_tanimi_id=None,
                olusturan_kullanici_id=creator.id,
            )
            session.commit()
            session.execute(
                text(
                    "CREATE VIEW rapor_kategori_ozeti_v AS "
                    "SELECT 2026 AS yil, 8 AS ay, 'GIDER' AS tur, "
                    f"{category.id} AS kategori_tanimi_id, 'Test' AS kategori_adi, "
                    "25.00 AS tutar, 1 AS islem_sayisi"
                )
            )
            durumlar = {row["id"]: row for row in _normalize_plan_durumu(session, "2026-08")}
            assert durumlar[row.id]["harcanan"] == Decimal("25.00")
            assert durumlar[row.id]["kalan"] == Decimal("75.00")
            assert durumlar[kategorisiz.id]["harcanan"] == Decimal("0")
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("donem", "hedef_tutar", "para_birimi", "hata"),
    [
        ("bozuk", Decimal("1"), "TRY", "donemi"),
        ("2026-13", Decimal("1"), "TRY", "donemi"),
        ("2026-08", Decimal("0"), "TRY", "pozitif"),
        ("2026-08", Decimal("1"), "TL", "uc harfli"),
    ],
)
def test_plan_mutasyonu_gecersiz_degerleri_reddeder(
    tmp_path: Path,
    donem: str,
    hedef_tutar: Decimal,
    para_birimi: str,
    hata: str,
) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'gecersiz-plan.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session, pytest.raises(ValueError, match=hata):
            plan_olustur(
                session,
                ad="Test",
                donem=donem,
                hedef_tutar=hedef_tutar,
                para_birimi=para_birimi,
                kategori_tanimi_id=None,
                olusturan_kullanici_id=1,
            )
    finally:
        engine.dispose()


def test_plan_mutasyonu_bos_ad_ve_bilinmeyen_kategoriyi_reddeder(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'plan-dogrulama.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            with pytest.raises(ValueError, match="bos olamaz"):
                plan_olustur(
                    session,
                    ad="   ",
                    donem="2026-08",
                    hedef_tutar=Decimal("1"),
                    para_birimi="TRY",
                    kategori_tanimi_id=None,
                    olusturan_kullanici_id=1,
                )
            with pytest.raises(ValueError, match="bulunamadi"):
                plan_olustur(
                    session,
                    ad="Test",
                    donem="2026-08",
                    hedef_tutar=Decimal("1"),
                    para_birimi="TRY",
                    kategori_tanimi_id=999,
                    olusturan_kullanici_id=1,
                )
    finally:
        engine.dispose()
