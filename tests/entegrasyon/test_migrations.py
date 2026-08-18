import os
import uuid
from datetime import UTC, date, datetime

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from akilli_kasa.db.session import engine_olustur
from akilli_kasa.guvenlik.access import AccessKimligi
from akilli_kasa.guvenlik.yetkilendirme import kullanici_baglamini_bul


def _postgresql_kurum_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            bootstrap_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi = 'system-bootstrap'")
            ).scalar_one()
            kurum_idleri: list[int] = []
            for sira in (1, 2):
                kurum_idleri.append(
                    connection.execute(
                        text(
                            "INSERT INTO kurum "
                            "(kurum_kodu, kurum_turu, durum, kisa_ad, uuid, "
                            "olusturan_kullanici_id, versiyon_no) VALUES "
                            "(:kod, 'BANKA', 'AKTIF', :ad, :uuid, :kullanici_id, 1) "
                            "RETURNING id"
                        ),
                        {
                            "kod": f"PG_ORNEK_{sira}",
                            "ad": f"PG Ornek {sira}",
                            "uuid": uuid.uuid4(),
                            "kullanici_id": bootstrap_id,
                        },
                    ).scalar_one()
                )
            birim_uuid = uuid.uuid4()
            ust_birim_id = connection.execute(
                text(
                    "INSERT INTO kurum_birimi "
                    "(kurum_id, birim_kodu, birim_turu, durum, ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:kurum_id, '001', 'SUBE', 'AKTIF', 'PG Ornek Sube', :uuid, "
                    ":kullanici_id, 1) RETURNING id"
                ),
                {
                    "kurum_id": kurum_idleri[0],
                    "uuid": birim_uuid,
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE kurum_birimi SET uuid = :yeni WHERE uuid = :eski"),
                {"yeni": uuid.uuid4(), "eski": birim_uuid},
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO kurum_birimi "
                    "(kurum_id, ust_kurum_birimi_id, birim_turu, durum, ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:kurum_id, :ust_birim_id, 'SUBE', 'AKTIF', 'Gecersiz Alt Birim', "
                    ":uuid, :kullanici_id, 1)"
                ),
                {
                    "kurum_id": kurum_idleri[1],
                    "ust_birim_id": ust_birim_id,
                    "uuid": uuid.uuid4(),
                    "kullanici_id": bootstrap_id,
                },
            )
    finally:
        engine.dispose()


def _personel_cekirdek_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            bootstrap_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi = 'system-bootstrap'")
            ).scalar_one()
            kisi_idleri = [
                connection.execute(
                    text(
                        "INSERT INTO kisi (ad, soyad, uuid, olusturan_kullanici_id) "
                        "VALUES (:ad, 'Test', :uuid, :kullanici_id) RETURNING id"
                    ),
                    {
                        "ad": f"Personel {sira}",
                        "uuid": str(uuid.uuid4()),
                        "kullanici_id": bootstrap_id,
                    },
                ).scalar_one()
                for sira in (1, 2)
            ]
            personel_uuid = str(uuid.uuid4())
            personel_idleri = [
                connection.execute(
                    text(
                        "INSERT INTO personel "
                        "(kisi_id, durum, uuid, olusturan_kullanici_id, versiyon_no) "
                        "VALUES (:kisi_id, 'AKTIF', :uuid, :kullanici_id, 1) RETURNING id"
                    ),
                    {
                        "kisi_id": kisi_id,
                        "uuid": personel_uuid if sira == 0 else str(uuid.uuid4()),
                        "kullanici_id": bootstrap_id,
                    },
                ).scalar_one()
                for sira, kisi_id in enumerate(kisi_idleri)
            ]
            kurum_idleri = [
                connection.execute(
                    text(
                        "INSERT INTO kurum "
                        "(kurum_kodu, kurum_turu, durum, kisa_ad, uuid, "
                        "olusturan_kullanici_id, versiyon_no) VALUES "
                        "(:kod, 'ISVEREN', 'AKTIF', :ad, :uuid, :kullanici_id, 1) "
                        "RETURNING id"
                    ),
                    {
                        "kod": f"PERSONEL_TEST_{sira}",
                        "ad": f"Personel Test {sira}",
                        "uuid": str(uuid.uuid4()),
                        "kullanici_id": bootstrap_id,
                    },
                ).scalar_one()
                for sira in (1, 2)
            ]
            birim_id = connection.execute(
                text(
                    "INSERT INTO kurum_birimi "
                    "(kurum_id, birim_turu, durum, ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:kurum_id, 'ISYERI', 'AKTIF', 'Test Birimi', :uuid, "
                    ":kullanici_id, 1) RETURNING id"
                ),
                {
                    "kurum_id": kurum_idleri[0],
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()
            istihdam_idleri = [
                connection.execute(
                    text(
                        "INSERT INTO istihdam "
                        "(personel_id, isveren_kurum_id, durum, baslangic_tarihi, uuid, "
                        "olusturan_kullanici_id, versiyon_no) VALUES "
                        "(:personel_id, :kurum_id, 'AKTIF', :tarih, :uuid, "
                        ":kullanici_id, 1) RETURNING id"
                    ),
                    {
                        "personel_id": personel_idleri[sira],
                        "kurum_id": kurum_idleri[sira],
                        "tarih": date(2026, 1, 1),
                        "uuid": str(uuid.uuid4()),
                        "kullanici_id": bootstrap_id,
                    },
                ).scalar_one()
                for sira in (0, 1)
            ]
            sozlesme_id = connection.execute(
                text(
                    "INSERT INTO ucret_sozlesmesi "
                    "(istihdam_id, revizyon_no, ucret_turu, durum, "
                    "gecerlilik_baslangic_tarihi, brut_ucret_tutari, para_birimi, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:istihdam_id, 1, 'AYLIK', 'ONAYLANDI', :tarih, 100, 'TRY', "
                    ":uuid, :kullanici_id, 1) RETURNING id"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "tarih": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO yan_hak_tanimi "
                    "(istihdam_id, yan_hak_kodu, yan_hak_turu, saglama_bicimi, durum, "
                    "gecerlilik_baslangic_tarihi, ad, uuid, olusturan_kullanici_id, "
                    "versiyon_no) VALUES "
                    "(:istihdam_id, 'YEMEK', 'YEMEK', 'KART_CUZDAN', 'AKTIF', "
                    ":tarih, 'Yemek', :uuid, :kullanici_id, 1)"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "tarih": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE personel SET uuid = :yeni WHERE uuid = :eski"),
                {"yeni": str(uuid.uuid4()), "eski": personel_uuid},
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO istihdam "
                    "(personel_id, isveren_kurum_id, kurum_birimi_id, durum, "
                    "baslangic_tarihi, uuid, olusturan_kullanici_id, versiyon_no) "
                    "VALUES (:personel_id, :kurum_id, :birim_id, 'AKTIF', :tarih, "
                    ":uuid, :kullanici_id, 1)"
                ),
                {
                    "personel_id": personel_idleri[1],
                    "kurum_id": kurum_idleri[1],
                    "birim_id": birim_id,
                    "tarih": date(2027, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO ucret_sozlesmesi "
                    "(istihdam_id, revizyon_no, ucret_turu, durum, "
                    "gecerlilik_baslangic_tarihi, brut_ucret_tutari, para_birimi, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:istihdam_id, 2, 'AYLIK', 'ONAYLANDI', :tarih, 200, 'TRY', "
                    ":uuid, :kullanici_id, 1)"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "tarih": date(2026, 2, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO yan_hak_tanimi "
                    "(istihdam_id, yan_hak_kodu, yan_hak_turu, saglama_bicimi, durum, "
                    "gecerlilik_baslangic_tarihi, ad, uuid, olusturan_kullanici_id, "
                    "versiyon_no) VALUES "
                    "(:istihdam_id, 'YEMEK', 'YEMEK', 'KART_CUZDAN', 'AKTIF', "
                    ":tarih, 'Yemek 2', :uuid, :kullanici_id, 1)"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "tarih": date(2026, 2, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO istihdam "
                    "(personel_id, isveren_kurum_id, durum, baslangic_tarihi, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:personel_id, :kurum_id, 'AKTIF', :tarih, :uuid, "
                    ":kullanici_id, 1)"
                ),
                {
                    "personel_id": personel_idleri[0],
                    "kurum_id": kurum_idleri[0],
                    "tarih": date(2026, 6, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO ucret_sozlesmesi "
                    "(istihdam_id, yerine_gectigi_ucret_sozlesmesi_id, revizyon_no, "
                    "ucret_turu, durum, gecerlilik_baslangic_tarihi, "
                    "brut_ucret_tutari, para_birimi, uuid, olusturan_kullanici_id, "
                    "versiyon_no) VALUES "
                    "(:istihdam_id, :onceki_id, 1, 'AYLIK', 'TASLAK', :tarih, "
                    "100, 'TRY', :uuid, :kullanici_id, 1)"
                ),
                {
                    "istihdam_id": istihdam_idleri[1],
                    "onceki_id": sozlesme_id,
                    "tarih": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )
    finally:
        engine.dispose()


def _bordro_kanit_kisitlarini_dogrula(db_url: str) -> None:
    _personel_cekirdek_kisitlarini_dogrula(db_url)
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            bootstrap_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi = 'system-bootstrap'")
            ).scalar_one()
            istihdam_idleri = (
                connection.execute(
                    text(
                        "SELECT i.id FROM istihdam i "
                        "JOIN kurum k ON k.id = i.isveren_kurum_id "
                        "WHERE k.kurum_kodu IN ('PERSONEL_TEST_1', 'PERSONEL_TEST_2') "
                        "ORDER BY k.kurum_kodu"
                    )
                )
                .scalars()
                .all()
            )
            yan_hak_id = connection.execute(
                text(
                    "SELECT id FROM yan_hak_tanimi "
                    "WHERE istihdam_id = :istihdam_id AND yan_hak_kodu = 'YEMEK'"
                ),
                {"istihdam_id": istihdam_idleri[0]},
            ).scalar_one()
            kaynak_idleri: list[int] = []
            for sira in range(1, 7):
                kaynak_idleri.append(
                    connection.execute(
                        text(
                            "INSERT INTO kaynak_dosya "
                            "(sha256, orijinal_ad, saklanan_yol, kaynak_turu, "
                            "boyut_bayt, durum, uuid, olusturulma_zamani) VALUES "
                            "(:sha, :ad, :yol, 'TEST', 1, 'ISLENDI', :uuid, :zaman) "
                            "RETURNING id"
                        ),
                        {
                            "sha": f"{sira:064x}",
                            "ad": f"sentetik-{sira}.pdf",
                            "yol": f"/sentetik/{sira}",
                            "uuid": str(uuid.uuid4()),
                            "zaman": datetime(2026, 1, 1, tzinfo=UTC),
                        },
                    ).scalar_one()
                )
            bordro_uuid = str(uuid.uuid4())
            bordro_id = connection.execute(
                text(
                    "INSERT INTO bordro_kaydi "
                    "(istihdam_id, kaynak_dosya_id, donem_tarihi, revizyon_no, durum, "
                    "aylik_net_ucret_tutari, para_birimi, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:istihdam_id, :kaynak_id, :donem, 1, 'ONAYLANDI', 100, 'TRY', "
                    ":uuid, :kullanici_id, 1) RETURNING id"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "kaynak_id": kaynak_idleri[0],
                    "donem": date(2026, 1, 1),
                    "uuid": bordro_uuid,
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()
            kalem_id = connection.execute(
                text(
                    "INSERT INTO bordro_kalemi "
                    "(bordro_kaydi_id, kalem_kodu, kalem_turu, deger_turu, "
                    "bordro_etkisi, sira_no, tutar, para_birimi, ad, uuid, "
                    "olusturan_kullanici_id) VALUES "
                    "(:bordro_id, 'OZEL_ODUL_NET', 'KAZANC', 'TUTAR', "
                    "'NET_ARTIRIR', 1, 10, 'TRY', 'Ozel Odul', :uuid, "
                    ":kullanici_id) RETURNING id"
                ),
                {
                    "bordro_id": bordro_id,
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()
            ikinci_bordro_id = connection.execute(
                text(
                    "INSERT INTO bordro_kaydi "
                    "(istihdam_id, kaynak_dosya_id, donem_tarihi, revizyon_no, durum, "
                    "uuid, olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:istihdam_id, :kaynak_id, :donem, 1, 'TASLAK', :uuid, "
                    ":kullanici_id, 1) RETURNING id"
                ),
                {
                    "istihdam_id": istihdam_idleri[1],
                    "kaynak_id": kaynak_idleri[2],
                    "donem": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()
            ikinci_sozlesme_id = connection.execute(
                text(
                    "INSERT INTO ucret_sozlesmesi "
                    "(istihdam_id, revizyon_no, ucret_turu, durum, "
                    "gecerlilik_baslangic_tarihi, brut_ucret_tutari, para_birimi, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:istihdam_id, 1, 'AYLIK', 'TASLAK', :tarih, 100, 'TRY', :uuid, "
                    ":kullanici_id, 1) RETURNING id"
                ),
                {
                    "istihdam_id": istihdam_idleri[1],
                    "tarih": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()
            bildirim_id = connection.execute(
                text(
                    "INSERT INTO ucret_bildirimi_kaniti "
                    "(istihdam_id, kaynak_dosya_id, bildirim_turu, belge_tarihi, "
                    "net_tutari, para_birimi, uuid, olusturan_kullanici_id) VALUES "
                    "(:istihdam_id, :kaynak_id, 'PRIM_OZEL_ODUL', :tarih, 10, 'TRY', "
                    ":uuid, :kullanici_id) RETURNING id"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "kaynak_id": kaynak_idleri[1],
                    "tarih": date(2026, 1, 15),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO ucret_bildirimi_eslesmesi "
                    "(ucret_bildirimi_kaniti_id, bordro_kalemi_id, karar_kullanici_id, "
                    "karar_zamani, eslesme_nedeni, uuid, olusturan_kullanici_id) VALUES "
                    "(:bildirim_id, :kalem_id, :kullanici_id, :zaman, 'Sentetik kanit', "
                    ":uuid, :kullanici_id)"
                ),
                {
                    "bildirim_id": bildirim_id,
                    "kalem_id": kalem_id,
                    "kullanici_id": bootstrap_id,
                    "zaman": datetime(2026, 1, 16, tzinfo=UTC),
                    "uuid": str(uuid.uuid4()),
                },
            )
            artis_bildirimi_id = connection.execute(
                text(
                    "INSERT INTO ucret_bildirimi_kaniti "
                    "(istihdam_id, kaynak_dosya_id, bildirim_turu, belge_tarihi, "
                    "oran, uuid, olusturan_kullanici_id) VALUES "
                    "(:istihdam_id, :kaynak_id, 'UCRET_ARTISI', :tarih, 10, :uuid, "
                    ":kullanici_id) RETURNING id"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "kaynak_id": kaynak_idleri[5],
                    "tarih": date(2026, 1, 20),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            ).scalar_one()

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO bordro_kaydi "
                    "(istihdam_id, kaynak_dosya_id, donem_tarihi, revizyon_no, durum, "
                    "uuid, olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:istihdam_id, :kaynak_id, :donem, 1, 'TASLAK', :uuid, "
                    ":kullanici_id, 1)"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "kaynak_id": kaynak_idleri[3],
                    "donem": date(2026, 2, 2),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO bordro_kaydi "
                    "(istihdam_id, kaynak_dosya_id, donem_tarihi, revizyon_no, durum, "
                    "uuid, olusturan_kullanici_id, versiyon_no) VALUES "
                    "(:istihdam_id, :kaynak_id, :donem, 2, 'ONAYLANDI', :uuid, "
                    ":kullanici_id, 1)"
                ),
                {
                    "istihdam_id": istihdam_idleri[0],
                    "kaynak_id": kaynak_idleri[4],
                    "donem": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO bordro_kalemi "
                    "(bordro_kaydi_id, kalem_kodu, kalem_turu, deger_turu, "
                    "bordro_etkisi, sira_no, tutar, sayisal_deger, para_birimi, ad, "
                    "uuid, olusturan_kullanici_id) VALUES "
                    "(:bordro_id, 'XOR_HATA', 'BILGI', 'TUTAR', 'BILGI', 2, 1, 1, "
                    "'TRY', 'XOR Hata', :uuid, :kullanici_id)"
                ),
                {
                    "bordro_id": bordro_id,
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE bordro_kalemi SET ad = 'Degisti' WHERE id = :id"),
                {"id": kalem_id},
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE bordro_kaydi SET uuid = :uuid WHERE id = :id"),
                {"uuid": str(uuid.uuid4()), "id": bordro_id},
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO bordro_yan_hak "
                    "(bordro_kaydi_id, yan_hak_tanimi_id, tahakkuk_tutari, "
                    "para_birimi, uuid, olusturan_kullanici_id) VALUES "
                    "(:bordro_id, :yan_hak_id, 10, 'TRY', :uuid, :kullanici_id)"
                ),
                {
                    "bordro_id": ikinci_bordro_id,
                    "yan_hak_id": yan_hak_id,
                    "uuid": str(uuid.uuid4()),
                    "kullanici_id": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO ucret_bildirimi_eslesmesi "
                    "(ucret_bildirimi_kaniti_id, ucret_sozlesmesi_id, "
                    "karar_kullanici_id, karar_zamani, eslesme_nedeni, uuid, "
                    "olusturan_kullanici_id) VALUES "
                    "(:bildirim_id, :sozlesme_id, :kullanici_id, :zaman, "
                    "'Gecersiz istihdam', :uuid, :kullanici_id)"
                ),
                {
                    "bildirim_id": artis_bildirimi_id,
                    "sozlesme_id": ikinci_sozlesme_id,
                    "kullanici_id": bootstrap_id,
                    "zaman": datetime(2026, 1, 21, tzinfo=UTC),
                    "uuid": str(uuid.uuid4()),
                },
            )
    finally:
        engine.dispose()


def _finansal_urun_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
            ).scalar_one()
            person_id = connection.execute(
                text(
                    "INSERT INTO kisi (ad, soyad, uuid, olusturan_kullanici_id) "
                    "VALUES ('Finansal', 'Test', :uuid, :user_id) RETURNING id"
                ),
                {"uuid": str(uuid.uuid4()), "user_id": user_id},
            ).scalar_one()
            institution_id = connection.execute(
                text(
                    "INSERT INTO kurum (kurum_kodu, kurum_turu, durum, kisa_ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "('FINANSAL_TEST', 'BANKA', 'AKTIF', 'Finansal Test', :uuid, "
                    ":user_id, 1) RETURNING id"
                ),
                {"uuid": str(uuid.uuid4()), "user_id": user_id},
            ).scalar_one()
            product_uuid = str(uuid.uuid4())
            product_id = connection.execute(
                text(
                    "INSERT INTO finansal_urun (kurum_id, urun_kodu, urun_turu, durum, "
                    "detay_durumu, para_birimi, ad, uuid, olusturan_kullanici_id, "
                    "versiyon_no) VALUES (:institution_id, 'FINANSAL_TEST_1', "
                    "'BANKA_HESABI', 'AKTIF', 'BEKLIYOR', 'TRY', 'Test Hesabi', "
                    ":uuid, :user_id, 1) RETURNING id"
                ),
                {
                    "institution_id": institution_id,
                    "uuid": product_uuid,
                    "user_id": user_id,
                },
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO finansal_urun_sahibi (finansal_urun_id, kisi_id, "
                    "sahiplik_rolu, birincil_mi, uuid, olusturan_kullanici_id, "
                    "versiyon_no) VALUES (:product_id, :person_id, 'SAHIP', true, "
                    ":uuid, :user_id, 1)"
                ),
                {
                    "product_id": product_id,
                    "person_id": person_id,
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            )
            reference_uuid = str(uuid.uuid4())
            connection.execute(
                text(
                    "INSERT INTO finansal_urun_referansi (finansal_urun_id, "
                    "referans_turu, referans_sonu, kaynak_sistemi, uuid, "
                    "olusturan_kullanici_id) VALUES (:product_id, 'HESAP_SONU', "
                    "'1234', 'TEST', :uuid, :user_id)"
                ),
                {
                    "product_id": product_id,
                    "uuid": reference_uuid,
                    "user_id": user_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE finansal_urun SET uuid=:new WHERE uuid=:old"),
                {"new": str(uuid.uuid4()), "old": product_uuid},
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("DELETE FROM finansal_urun_referansi WHERE uuid=:uuid"),
                {"uuid": reference_uuid},
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO finansal_urun_sahibi (finansal_urun_id, kisi_id, "
                    "sahiplik_rolu, birincil_mi, uuid, olusturan_kullanici_id, "
                    "versiyon_no) VALUES (:product_id, :person_id, 'SAHIP', false, "
                    ":uuid, :user_id, 1)"
                ),
                {
                    "product_id": product_id,
                    "person_id": person_id,
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            )
    finally:
        engine.dispose()


def _banka_kart_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
            ).scalar_one()
            person_id = connection.execute(
                text(
                    "INSERT INTO kisi (ad, soyad, uuid, olusturan_kullanici_id) "
                    "VALUES ('Banka', 'Kart', :uuid, :user_id) RETURNING id"
                ),
                {"uuid": str(uuid.uuid4()), "user_id": user_id},
            ).scalar_one()
            institution_id = connection.execute(
                text(
                    "INSERT INTO kurum (kurum_kodu, kurum_turu, durum, kisa_ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "('BANKA_KART_TEST', 'BANKA', 'AKTIF', 'Banka Kart Test', :uuid, "
                    ":user_id, 1) RETURNING id"
                ),
                {"uuid": str(uuid.uuid4()), "user_id": user_id},
            ).scalar_one()

            def product(code: str, product_type: str) -> int:
                return connection.execute(
                    text(
                        "INSERT INTO finansal_urun (kurum_id, urun_kodu, urun_turu, durum, "
                        "detay_durumu, para_birimi, ad, uuid, olusturan_kullanici_id, "
                        "versiyon_no) VALUES (:institution_id, :code, :type, 'AKTIF', "
                        "'BEKLIYOR', 'TRY', :code, :uuid, :user_id, 1) RETURNING id"
                    ),
                    {
                        "institution_id": institution_id,
                        "code": code,
                        "type": product_type,
                        "uuid": str(uuid.uuid4()),
                        "user_id": user_id,
                    },
                ).scalar_one()

            bank_product_id = product("BANKA_KART_BANK", "BANKA_HESABI")
            card_product_id = product("BANKA_KART_CARD", "KART_HESABI")
            bank_id = connection.execute(
                text(
                    "INSERT INTO banka_hesabi (finansal_urun_id, hesap_turu, "
                    "hesap_numarasi_sonu, uuid, olusturan_kullanici_id) VALUES "
                    "(:product_id, 'VADESIZ', '1234', :uuid, :user_id) RETURNING id"
                ),
                {
                    "product_id": bank_product_id,
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            ).scalar_one()
            card_account_id = connection.execute(
                text(
                    "INSERT INTO kart_hesabi (finansal_urun_id, uuid, olusturan_kullanici_id) "
                    "VALUES (:product_id, :uuid, :user_id) RETURNING id"
                ),
                {
                    "product_id": card_product_id,
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO kart (kart_hesabi_id, kart_hamili_kisi_id, kart_sonu, "
                    "kart_turu, kart_formu, hamil_turu, durum, ad, uuid, "
                    "olusturan_kullanici_id) VALUES (:account_id, :person_id, '5678', "
                    "'KREDI', 'FIZIKSEL', 'ASIL', 'AKTIF', 'Test Kart', :uuid, :user_id)"
                ),
                {
                    "account_id": card_account_id,
                    "person_id": person_id,
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            )
            snapshot_uuid = str(uuid.uuid4())
            connection.execute(
                text(
                    "INSERT INTO kart_durum_goruntusu (kart_hesabi_id, durum_zamani, "
                    "kart_limiti, para_birimi, kaynak_sistemi, uuid, "
                    "olusturan_kullanici_id) VALUES (:account_id, :zaman, 1000, 'TRY', "
                    "'TEST', :uuid, :user_id)"
                ),
                {
                    "account_id": card_account_id,
                    "zaman": datetime(2026, 8, 1, tzinfo=UTC),
                    "uuid": snapshot_uuid,
                    "user_id": user_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO banka_hesabi (finansal_urun_id, hesap_turu, uuid, "
                    "olusturan_kullanici_id) VALUES (:product_id, 'VADESIZ', :uuid, :user_id)"
                ),
                {
                    "product_id": card_product_id,
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE kart_durum_goruntusu SET kart_limiti=2000 WHERE uuid=:uuid"),
                {"uuid": snapshot_uuid},
            )
        assert bank_id > 0
    finally:
        engine.dispose()


def _kredi_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
            ).scalar_one()
            institution_id = connection.execute(
                text(
                    "INSERT INTO kurum (kurum_kodu, kurum_turu, durum, kisa_ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES "
                    "('KREDI_TEST', 'BANKA', 'AKTIF', 'Kredi Test', :uuid, :user_id, 1) "
                    "RETURNING id"
                ),
                {"uuid": str(uuid.uuid4()), "user_id": user_id},
            ).scalar_one()

            def product(code: str, product_type: str) -> int:
                return connection.execute(
                    text(
                        "INSERT INTO finansal_urun (kurum_id, urun_kodu, urun_turu, durum, "
                        "detay_durumu, para_birimi, ad, uuid, olusturan_kullanici_id, "
                        "versiyon_no) VALUES (:institution_id, :code, :type, 'AKTIF', "
                        "'BEKLIYOR', 'TRY', :code, :uuid, :user_id, 1) RETURNING id"
                    ),
                    {
                        "institution_id": institution_id,
                        "code": code,
                        "type": product_type,
                        "uuid": str(uuid.uuid4()),
                        "user_id": user_id,
                    },
                ).scalar_one()

            credit_product_id = product("KREDI_TEST_1", "KREDI")
            wrong_product_id = product("KREDI_TEST_2", "BANKA_HESABI")
            source_file_id = connection.execute(
                text(
                    "INSERT INTO kaynak_dosya (sha256, orijinal_ad, saklanan_yol, "
                    "kaynak_turu, boyut_bayt, durum, uuid, olusturulma_zamani) VALUES "
                    "(:sha, 'plan.pdf', 'plan.pdf', 'KREDI_ODEME_PLANI', 1, "
                    "'ISLENDI', :uuid, :time) RETURNING id"
                ),
                {
                    "sha": "e" * 64,
                    "uuid": str(uuid.uuid4()),
                    "time": datetime(2026, 1, 1, tzinfo=UTC),
                },
            ).scalar_one()
            contract_id = connection.execute(
                text(
                    "INSERT INTO kredi_sozlesmesi (finansal_urun_id, kredi_turu, "
                    "sozlesme_referansi, durum, kullandirim_tarihi, kredi_tutari, "
                    "sozlesme_faiz_orani, toplam_taksit_sayisi, para_birimi, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES (:product_id, 'DIGER', "
                    "'1234', 'AKTIF', :date, 100, 1, 1, 'TRY', :uuid, :user_id, 1) "
                    "RETURNING id"
                ),
                {
                    "product_id": credit_product_id,
                    "date": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO kredi_odeme_plani (kredi_sozlesmesi_id, kaynak_dosya_id, "
                    "revizyon_no, gecerlilik_baslangic_tarihi, plan_nedeni, durum, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES (:contract_id, "
                    ":source_file_id, 1, :date, 'ILK_PLAN', 'GECERLI', :uuid, :user_id, 1)"
                ),
                {
                    "contract_id": contract_id,
                    "source_file_id": source_file_id,
                    "date": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            )
            snapshot_uuid = str(uuid.uuid4())
            connection.execute(
                text(
                    "INSERT INTO kredi_durum_goruntusu (kredi_sozlesmesi_id, "
                    "kaynak_dosya_id, durum_zamani, kalan_toplam_borc, para_birimi, "
                    "kaynak_sistemi, uuid, olusturan_kullanici_id) VALUES (:contract_id, "
                    ":source_file_id, :time, 100, 'TRY', 'TEST', :uuid, :user_id)"
                ),
                {
                    "contract_id": contract_id,
                    "source_file_id": source_file_id,
                    "time": datetime(2026, 1, 1, tzinfo=UTC),
                    "uuid": snapshot_uuid,
                    "user_id": user_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO kredi_sozlesmesi (finansal_urun_id, kredi_turu, "
                    "sozlesme_referansi, durum, kullandirim_tarihi, kredi_tutari, "
                    "sozlesme_faiz_orani, toplam_taksit_sayisi, para_birimi, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES (:product_id, 'DIGER', "
                    "'5678', 'AKTIF', :date, 100, 1, 1, 'TRY', :uuid, :user_id, 1)"
                ),
                {
                    "product_id": wrong_product_id,
                    "date": date(2026, 1, 1),
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE kredi_durum_goruntusu SET kalan_toplam_borc=90 WHERE uuid=:uuid"),
                {"uuid": snapshot_uuid},
            )
    finally:
        engine.dispose()


def _kaynak_islem_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
            ).scalar_one()
            source_uuid = str(uuid.uuid4())
            source_file_id = connection.execute(
                text(
                    "INSERT INTO kaynak_dosya (sha256, orijinal_ad, saklanan_yol, "
                    "kaynak_turu, boyut_bayt, durum, uuid, olusturulma_zamani) VALUES "
                    "(:sha, 'hareket.pdf', 'hareket.pdf', 'TEST', 1, 'ISLENDI', "
                    ":uuid, :time) RETURNING id"
                ),
                {
                    "sha": "f" * 64,
                    "uuid": source_uuid,
                    "time": datetime(2026, 1, 1, tzinfo=UTC),
                },
            ).scalar_one()
            processing_id = connection.execute(
                text(
                    "INSERT INTO kaynak_isleme (kaynak_dosya_id, isleyici_adi, "
                    "isleyici_surumu, deneme_no, calistirici_turu, durum, "
                    "baslama_zamani, bitis_zamani, uuid, olusturulma_zamani, "
                    "olusturan_kullanici_id) VALUES (:file_id, 'test', '1', 1, "
                    "'TEST', 'TAMAMLANDI', :time, :time, :uuid, :time, :user_id) "
                    "RETURNING id"
                ),
                {
                    "file_id": source_file_id,
                    "time": datetime(2026, 1, 1, tzinfo=UTC),
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            ).scalar_one()
            record_uuid = str(uuid.uuid4())
            connection.execute(
                text(
                    "INSERT INTO kaynak_kayit (kaynak_dosya_id, kaynak_isleme_id, "
                    "sira_no, ham_metin, ham_veri, para_birimi, kayit_turu, uuid, "
                    "olusturulma_zamani) VALUES (:file_id, :processing_id, 1, "
                    "'sentetik', '{}', 'TRY', 'MESAJ', :uuid, :time)"
                ),
                {
                    "file_id": source_file_id,
                    "processing_id": processing_id,
                    "uuid": record_uuid,
                    "time": datetime(2026, 1, 1, tzinfo=UTC),
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE kaynak_dosya SET uuid=:new_uuid WHERE uuid=:uuid"),
                {"new_uuid": str(uuid.uuid4()), "uuid": source_uuid},
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE kaynak_kayit SET ham_metin='degisti' WHERE uuid=:uuid"),
                {"uuid": record_uuid},
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("DELETE FROM kaynak_kayit WHERE uuid=:uuid"), {"uuid": record_uuid}
            )
    finally:
        engine.dispose()


def _kategori_mutabakat_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
            ).scalar_one()
            category_uuid = str(uuid.uuid4())
            category_id = connection.execute(
                text(
                    "INSERT INTO kategori_tanimi (kategori_kodu, tur, ad, sira_no, "
                    "aktif_mi, uuid, olusturan_kullanici_id, versiyon_no) VALUES "
                    "('TEST_GIDER', 'GIDER', 'Test gider', 1, true, :uuid, :user_id, 1) "
                    "RETURNING id"
                ),
                {"uuid": category_uuid, "user_id": user_id},
            ).scalar_one()
            transaction_id = connection.execute(
                text(
                    "INSERT INTO islem (tur, durum, islem_zamani, tutar, para_birimi, "
                    "aciklama, raporlama_disi, uuid, olusturulma_zamani, "
                    "guncellenme_zamani, versiyon_no) VALUES ('GIDER', 'ONAYLANDI', "
                    ":time, 10, 'TRY', 'sentetik', false, :uuid, :time, :time, 1) "
                    "RETURNING id"
                ),
                {"time": datetime(2026, 1, 1, tzinfo=UTC), "uuid": str(uuid.uuid4())},
            ).scalar_one()
            assignment_uuid = str(uuid.uuid4())
            connection.execute(
                text(
                    "INSERT INTO islem_kategori_atamasi (islem_id, kategori_tanimi_id, "
                    "atama_turu, guven_skoru, gerekce, durum, uuid, "
                    "olusturan_kullanici_id) VALUES (:transaction_id, :category_id, "
                    "'KULLANICI', 100, 'test', 'GECERLI', :uuid, :user_id)"
                ),
                {
                    "transaction_id": transaction_id,
                    "category_id": category_id,
                    "uuid": assignment_uuid,
                    "user_id": user_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO kategori_tanimi (kategori_kodu, tur, ad, sira_no, "
                    "aktif_mi, uuid, olusturan_kullanici_id, versiyon_no) VALUES "
                    "('TEST_GIDER_2', 'GIDER', 'Test gider', 2, true, :uuid, :user_id, 1)"
                ),
                {"uuid": str(uuid.uuid4()), "user_id": user_id},
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE kategori_tanimi SET uuid=:new_uuid WHERE uuid=:uuid"),
                {"new_uuid": str(uuid.uuid4()), "uuid": category_uuid},
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE islem_kategori_atamasi SET gerekce='degisti' WHERE uuid=:uuid"),
                {"uuid": assignment_uuid},
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("DELETE FROM islem_kategori_atamasi WHERE uuid=:uuid"),
                {"uuid": assignment_uuid},
            )
    finally:
        engine.dispose()


def _rapor_snapshot_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
            ).scalar_one()
            institution_id = connection.execute(
                text(
                    "INSERT INTO kurum (kurum_kodu, kurum_turu, durum, kisa_ad, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES ('RAPOR_TEST_BANKA', "
                    "'BANKA', 'AKTIF', 'Rapor Test Banka', :uuid, :user_id, 1) "
                    "RETURNING id"
                ),
                {"uuid": str(uuid.uuid4()), "user_id": user_id},
            ).scalar_one()
            source_file_id = connection.execute(
                text(
                    "INSERT INTO kaynak_dosya (sha256, orijinal_ad, saklanan_yol, "
                    "kaynak_turu, boyut_bayt, durum, uuid, olusturulma_zamani) VALUES "
                    "(:sha, 'rapor.pdf', 'rapor.pdf', 'TEST', 1, 'ISLENDI', :uuid, "
                    ":time) RETURNING id"
                ),
                {
                    "sha": "a1" * 32,
                    "uuid": str(uuid.uuid4()),
                    "time": datetime(2026, 1, 1, tzinfo=UTC),
                },
            ).scalar_one()
            snapshot_uuid = str(uuid.uuid4())
            snapshot_id = connection.execute(
                text(
                    "INSERT INTO borc_goruntusu (kesim_zamani, para_birimi, toplam_borc, "
                    "kaynak_sistemi, durum, uuid, olusturan_kullanici_id) VALUES (:time, "
                    "'TRY', 100, 'TEST', 'ONAYLANDI', :uuid, :user_id) RETURNING id"
                ),
                {
                    "time": datetime(2026, 1, 1, tzinfo=UTC),
                    "uuid": snapshot_uuid,
                    "user_id": user_id,
                },
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO borc_goruntusu_kalemi (borc_goruntusu_id, kurum_id, "
                    "kalem_turu, tutar, para_birimi, uuid, olusturan_kullanici_id) "
                    "VALUES (:snapshot_id, :institution_id, 'KREDI', 100, 'TRY', "
                    ":uuid, :user_id)"
                ),
                {
                    "snapshot_id": snapshot_id,
                    "institution_id": institution_id,
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            )
            connection.execute(
                text(
                    "INSERT INTO borc_goruntusu_kaynagi (borc_goruntusu_id, "
                    "kaynak_dosya_id, uuid, olusturan_kullanici_id) VALUES "
                    "(:snapshot_id, :source_file_id, :uuid, :user_id)"
                ),
                {
                    "snapshot_id": snapshot_id,
                    "source_file_id": source_file_id,
                    "uuid": str(uuid.uuid4()),
                    "user_id": user_id,
                },
            )
            assert (
                connection.execute(
                    text("SELECT toplam_borc FROM rapor_guncel_borc_ozeti_v")
                ).scalar_one()
                == 100
            )
            assert (
                connection.execute(
                    text(
                        "SELECT count(*) FROM information_schema.views "
                        "WHERE table_schema='public' AND table_name LIKE 'rapor_%'"
                        if engine.dialect.name == "postgresql"
                        else "SELECT count(*) FROM sqlite_master WHERE type='view' "
                        "AND name LIKE 'rapor_%'"
                    )
                ).scalar_one()
                == 5
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE borc_goruntusu SET toplam_borc=90 WHERE uuid=:uuid"),
                {"uuid": snapshot_uuid},
            )
        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("DELETE FROM borc_goruntusu WHERE uuid=:uuid"),
                {"uuid": snapshot_uuid},
            )
    finally:
        engine.dispose()


def _kimlik_guvenlik_kisitlarini_dogrula(db_url: str) -> None:
    engine = engine_olustur(db_url)
    try:
        with engine.begin() as connection:
            bootstrap_id = connection.execute(
                text("SELECT id FROM kullanici WHERE kullanici_adi='system-bootstrap'")
            ).scalar_one()
            kisi_id = connection.execute(
                text(
                    "INSERT INTO kisi (ad, soyad, uuid, olusturan_kullanici_id, "
                    "versiyon_no) VALUES ('Guvenlik', 'Test', :uuid, :creator, 1) "
                    "RETURNING id"
                ),
                {"uuid": str(uuid.uuid4()), "creator": bootstrap_id},
            ).scalar_one()
            kullanici_id = connection.execute(
                text(
                    "INSERT INTO kullanici (kisi_id, kullanici_adi, gorunen_ad, "
                    "kullanici_turu, durum, uuid, olusturan_kullanici_id, versiyon_no) "
                    "VALUES (:kisi, 'guvenlik-test', 'Guvenlik Test', 'INSAN', 'AKTIF', "
                    ":uuid, :creator, 1) RETURNING id"
                ),
                {
                    "kisi": kisi_id,
                    "uuid": str(uuid.uuid4()),
                    "creator": bootstrap_id,
                },
            ).scalar_one()
            connection.execute(
                text(
                    "INSERT INTO kullanici_kimlik_saglayici "
                    "(kullanici_id, issuer, subject, audience, baglanma_zamani, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES (:user_id, :issuer, "
                    ":subject, 'audience', :start, :uuid, :creator, 1)"
                ),
                {
                    "user_id": kullanici_id,
                    "issuer": "https://example.cloudflareaccess.com",
                    "subject": "subject-1",
                    "start": datetime(2026, 1, 1, tzinfo=UTC),
                    "uuid": str(uuid.uuid4()),
                    "creator": bootstrap_id,
                },
            )
            rol_id = connection.execute(
                text("SELECT id FROM rol WHERE kod='GORUNTULEYICI'")
            ).scalar_one()
            rol_bagi_id = connection.execute(
                text(
                    "INSERT INTO kullanici_rol (kullanici_id, rol_id, "
                    "gecerlilik_baslangic_zamani, gecerlilik_bitis_zamani, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES (:user_id, :role_id, "
                    ":start, :end, :uuid, :creator, 1) RETURNING id"
                ),
                {
                    "user_id": kullanici_id,
                    "role_id": rol_id,
                    "start": datetime(2026, 1, 1, tzinfo=UTC),
                    "end": datetime(2026, 2, 1, tzinfo=UTC),
                    "uuid": str(uuid.uuid4()),
                    "creator": bootstrap_id,
                },
            ).scalar_one()
            yetki_id = connection.execute(
                text("SELECT id FROM yetki WHERE kod='RAPOR_GORUNTULE'")
            ).scalar_one()
            rol_yetki_id = connection.execute(
                text(
                    "SELECT id FROM rol_yetki WHERE rol_id=:role_id "
                    "AND yetki_id=:permission_id AND gecerlilik_bitis_zamani IS NULL"
                ),
                {
                    "role_id": rol_id,
                    "permission_id": yetki_id,
                },
            ).scalar_one()

        with Session(engine) as session:
            baglam = kullanici_baglamini_bul(
                session,
                AccessKimligi(
                    issuer="https://example.cloudflareaccess.com",
                    subject="subject-1",
                    audience="audience",
                    e_posta=None,
                ),
                simdi=datetime(2026, 1, 20, tzinfo=UTC),
            )
            assert baglam.kullanici_id == kullanici_id
            assert baglam.yetkiler == {
                "HAREKET_GORUNTULE",
                "FINANSAL_URUN_GORUNTULE",
                "BORDRO_GORUNTULE",
                "RAPOR_GORUNTULE",
            }

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO kullanici_kimlik_saglayici "
                    "(kullanici_id, issuer, subject, audience, baglanma_zamani, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES (:user_id, :issuer, "
                    ":subject, 'audience', :start, :uuid, :creator, 1)"
                ),
                {
                    "user_id": kullanici_id,
                    "issuer": "https://example.cloudflareaccess.com",
                    "subject": "subject-1",
                    "start": datetime(2026, 1, 2, tzinfo=UTC),
                    "uuid": str(uuid.uuid4()),
                    "creator": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO kullanici_rol (kullanici_id, rol_id, "
                    "gecerlilik_baslangic_zamani, gecerlilik_bitis_zamani, uuid, "
                    "olusturan_kullanici_id, versiyon_no) VALUES (:user_id, :role_id, "
                    ":start, :end, :uuid, :creator, 1)"
                ),
                {
                    "user_id": kullanici_id,
                    "role_id": rol_id,
                    "start": datetime(2026, 1, 15, tzinfo=UTC),
                    "end": datetime(2026, 3, 1, tzinfo=UTC),
                    "uuid": str(uuid.uuid4()),
                    "creator": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(text("DELETE FROM kullanici_rol WHERE id=:id"), {"id": rol_bagi_id})

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO rol_yetki (rol_id, yetki_id, "
                    "gecerlilik_baslangic_zamani, uuid, olusturan_kullanici_id) "
                    "VALUES (:role_id, :permission_id, :start, :uuid, :creator)"
                ),
                {
                    "role_id": rol_id,
                    "permission_id": yetki_id,
                    "start": datetime(2026, 1, 15, tzinfo=UTC),
                    "uuid": str(uuid.uuid4()),
                    "creator": bootstrap_id,
                },
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(text("DELETE FROM rol_yetki WHERE id=:id"), {"id": rol_yetki_id})

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(
                text("UPDATE yetki SET kod='DEGISTIRILDI' WHERE kod='RAPOR_GORUNTULE'")
            )

        with pytest.raises(DBAPIError), engine.begin() as connection:
            connection.execute(text("UPDATE rol SET ad='Degisti' WHERE kod='GORUNTULEYICI'"))
    finally:
        engine.dispose()


def test_migration_upgrade_downgrade(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    ayarlari_al.cache_clear()


def test_sqlite_personel_cekirdek_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'personel-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _personel_cekirdek_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_sqlite_bordro_kanit_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'bordro-kanit-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _bordro_kanit_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_sqlite_finansal_urun_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'finansal-urun-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _finansal_urun_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_sqlite_banka_kart_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'banka-kart-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _banka_kart_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_sqlite_kredi_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'kredi-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _kredi_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_sqlite_kaynak_islem_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'kaynak-islem-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _kaynak_islem_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_sqlite_kategori_mutabakat_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'kategori-mutabakat-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _kategori_mutabakat_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_sqlite_rapor_snapshot_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'rapor-snapshot-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _rapor_snapshot_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_sqlite_kimlik_guvenlik_migration_kisitlari(tmp_path, monkeypatch) -> None:
    db_url = f"sqlite:///{tmp_path / 'kimlik-guvenlik-migration.db'}"
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        _kimlik_guvenlik_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()


def test_postgresql_migration_upgrade_downgrade(monkeypatch) -> None:
    db_url = os.getenv("AKILLI_KASA_TEST_POSTGRES_URL")
    if not db_url:
        pytest.skip("Gecici PostgreSQL migration testi etkinlestirilmedi")
    if not (make_url(db_url).database or "").endswith("_test"):
        pytest.fail("PostgreSQL migration testi yalniz _test son ekli DB'de calisir")

    monkeypatch.setenv("AKILLI_KASA_CALISMA_PROFILI", "postgres_pilot")
    monkeypatch.setenv("AKILLI_KASA_DB_URL", db_url)
    from akilli_kasa.config import ayarlari_al

    ayarlari_al.cache_clear()
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        _postgresql_kurum_kisitlarini_dogrula(db_url)
        _bordro_kanit_kisitlarini_dogrula(db_url)
        _finansal_urun_kisitlarini_dogrula(db_url)
        _banka_kart_kisitlarini_dogrula(db_url)
        _kredi_kisitlarini_dogrula(db_url)
        _kaynak_islem_kisitlarini_dogrula(db_url)
        _kategori_mutabakat_kisitlarini_dogrula(db_url)
        _rapor_snapshot_kisitlarini_dogrula(db_url)
        _kimlik_guvenlik_kisitlarini_dogrula(db_url)
    finally:
        command.downgrade(config, "base")
        ayarlari_al.cache_clear()
