from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.api.routes import (
    KaynakOnayGirdi,
    TopluSiniflandirmaGirdi,
    finansal_aday_onayla,
    finansal_adaylari_toplu_siniflandir,
)
from akilli_kasa.db.base import Base
from akilli_kasa.db.session import engine_olustur
from akilli_kasa.domain.models import IslemKaynagi, KaynakDosya, KaynakKayit
from akilli_kasa.finansal_urun.models import FinansalUrun
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.mutabakat_hedef.models import KarsiTaraf, KategoriTanimi


class PostgreSQLOturumVekili:
    """SQLite test oturumunda yalniz rota secimini PostgreSQL olarak bildirir."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_bind(self):
        return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

    def __getattr__(self, ad: str):
        return getattr(self._session, ad)


def _temel_veri(session: Session):
    creator = Kullanici(
        id=100,
        kullanici_adi="local-owner",
        gorunen_ad="Yerel Sahip",
        kullanici_turu="SISTEM",
        durum="AKTIF",
        olusturan_kullanici_id=100,
    )
    session.add(creator)
    session.flush()
    bank = Kurum(
        kurum_kodu="ADAY_TEST_BANKA",
        kurum_turu="BANKA",
        durum="AKTIF",
        kisa_ad="Aday Test",
        olusturan_kullanici_id=creator.id,
    )
    session.add(bank)
    session.flush()
    product = FinansalUrun(
        kurum_id=bank.id,
        urun_kodu="ADAY_TEST_HESAP",
        urun_turu="BANKA_HESABI",
        durum="AKTIF",
        detay_durumu="BEKLIYOR",
        para_birimi="TRY",
        ad="Aday Test Hesabi",
        olusturan_kullanici_id=creator.id,
        versiyon_no=1,
    )
    category = KategoriTanimi(
        kategori_kodu="ADAY_TEST_GIDER",
        tur="GIDER",
        ad="Aday Test Gider",
        sira_no=1,
        aktif_mi=True,
        olusturan_kullanici_id=creator.id,
    )
    counterparty = KarsiTaraf(
        karsi_taraf_turu="ISYERI",
        ad="Aday Test Isyeri",
        normalize_ad="aday test isyeri",
        aktif_mi=True,
        olusturan_kullanici_id=creator.id,
    )
    source_file = KaynakDosya(
        sha256="b" * 64,
        orijinal_ad="aday.txt",
        saklanan_yol="aday.txt",
        kaynak_turu="TEST",
        boyut_bayt=1,
    )
    session.add_all([product, category, counterparty, source_file])
    session.flush()
    return creator, product, category, counterparty, source_file


def test_postgresql_tekil_aday_rotasi_kanitli_hareket_yazar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'tekil-aday.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator, product, category, counterparty, source_file = _temel_veri(session)
            source_record = KaynakKayit(
                kaynak_dosya_id=source_file.id,
                sira_no=1,
                ham_metin="Sentetik 25 TL",
                ham_veri={},
                tutar=Decimal("25.00"),
                para_birimi="TRY",
                aciklama="Sentetik",
                kayit_turu="TEST",
            )
            session.add(source_record)
            session.flush()
            request = SimpleNamespace(
                state=SimpleNamespace(kullanici=SimpleNamespace(kullanici_id=creator.id))
            )
            result = finansal_aday_onayla(
                source_record.id,
                KaynakOnayGirdi(
                    tur="GIDER",
                    islem_zamani=datetime(2026, 8, 19, tzinfo=UTC),
                    kaynak_hesap_id=product.id,
                    kategori_id=category.id,
                    isyeri_id=counterparty.id,
                ),
                request,
                PostgreSQLOturumVekili(session),
            )
            assert result["tutar"] == Decimal("25.00")
            assert session.scalar(
                select(IslemKaynagi.id).where(IslemKaynagi.islem_id == result["id"])
            )
    finally:
        engine.dispose()


def test_postgresql_toplu_aday_rotasi_tarihsiz_kaydi_atlar(tmp_path: Path) -> None:
    engine = engine_olustur(f"sqlite:///{tmp_path / 'toplu-aday.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            creator, product, _, _, source_file = _temel_veri(session)
            session.add_all(
                [
                    KaynakKayit(
                        kaynak_dosya_id=source_file.id,
                        sira_no=sira,
                        ham_metin=f"Sentetik {tutar} TL",
                        ham_veri={},
                        islem_zamani=zaman,
                        tutar=tutar,
                        para_birimi="TRY",
                        aciklama="Sentetik",
                        kayit_turu="TEST",
                    )
                    for sira, tutar, zaman in (
                        (1, Decimal("200.00"), datetime(2026, 8, 19, tzinfo=UTC)),
                        (2, Decimal("50.00"), datetime(2026, 8, 19, tzinfo=UTC)),
                        (3, Decimal("75.00"), None),
                    )
                ]
            )
            session.flush()
            request = SimpleNamespace(
                state=SimpleNamespace(kullanici=SimpleNamespace(kullanici_id=creator.id))
            )
            result = finansal_adaylari_toplu_siniflandir(
                TopluSiniflandirmaGirdi(hesap_id=product.id),
                request,
                PostgreSQLOturumVekili(session),
            )
            assert result == {"gelir": 1, "gider": 1, "atlanan": 1}

            with pytest.raises(HTTPException) as error:
                finansal_adaylari_toplu_siniflandir(
                    TopluSiniflandirmaGirdi(hesap_id=999),
                    request,
                    PostgreSQLOturumVekili(session),
                )
            assert error.value.status_code == 404
    finally:
        engine.dispose()
