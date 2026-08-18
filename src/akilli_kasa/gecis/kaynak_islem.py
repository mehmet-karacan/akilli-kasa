from __future__ import annotations

import hashlib
import re
import unicodedata
import uuid as uuid_lib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.banka_kart.models import BankaHesabi, KartHesabi
from akilli_kasa.domain.models import (
    Bordro,
    Hesap,
    Islem,
    IslemKaynagi,
    KaynakDosya,
    KaynakIsleme,
    KaynakKayit,
)
from akilli_kasa.finansal_urun.models import FinansalUrun, FinansalUrunReferansi
from akilli_kasa.hareket_hedef.models import (
    BordroOdemeEslesmesi,
    HesapEkstresi,
    HesapEkstresiSatiri,
    IslemAyagi,
    KartEkstresi,
    KartEkstresiSatiri,
    KartHesabiOdemesi,
    KartTaksiti,
    KartTaksitPlani,
    KartTaksitYansimasi,
)
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.personel.models import BordroKaydi

AYAK_NAMESPACE = uuid_lib.UUID("059ff94c-51f3-4bec-91da-fbcd8af058bc")
HESAP_EKSTRE_NAMESPACE = uuid_lib.UUID("fd841c91-0f57-455a-b711-9389f14b99db")
HESAP_SATIR_NAMESPACE = uuid_lib.UUID("e6389500-7875-4f7b-9dcc-84b1f1f9419c")
KART_EKSTRE_NAMESPACE = uuid_lib.UUID("0cf2ad61-0e38-4d7d-b96d-b350448eaa2d")
KART_SATIR_NAMESPACE = uuid_lib.UUID("d0acc61a-2938-4d89-82ae-b10797a63b4d")
KART_ODEME_NAMESPACE = uuid_lib.UUID("8b59ab6a-c594-4f02-8691-63c7dd2fd8d3")
TAKSIT_PLAN_NAMESPACE = uuid_lib.UUID("a49caf82-2eaf-4bd2-a323-98fe7567bc1f")
TAKSIT_NAMESPACE = uuid_lib.UUID("a3810c24-1fc0-4b52-89b7-b619b750140d")
TAKSIT_YANSIMA_NAMESPACE = uuid_lib.UUID("ca497301-0f54-40b5-a1d3-4983ca0fcc62")
BORDRO_ESLESME_NAMESPACE = uuid_lib.UUID("1751f4dc-113e-4fd5-ab75-f0cc31322e0c")

BANK_STATEMENT_TYPES = {
    "halkbank_hesap_excel",
    "halkbank_hesap_ozeti",
    "isbankasi_hesap_excel",
    "isbankasi_hesap_ozeti",
}
CARD_STATEMENT_TYPES = {
    "halkbank_kredi_karti_ozeti",
    "isbankasi_kredi_karti_donem_ici",
    "isbankasi_kredi_karti_ozeti",
}


class KaynakIslemAktarimHatasi(RuntimeError):
    """Kaynak/canonical aktarim kapsam veya mutabakat ihlalini bildirir."""


@dataclass
class KaynakIslemAktarimSonucu:
    eklenen: dict[str, int] = field(default_factory=dict)
    kaynak_dosya_sayisi: int = 0
    kaynak_isleme_sayisi: int = 0
    kaynak_kayit_sayisi: int = 0
    islem_sayisi: int = 0
    islem_kaynagi_sayisi: int = 0
    islem_ayagi_sayisi: int = 0
    hesap_ekstresi_sayisi: int = 0
    hesap_satiri_sayisi: int = 0
    kart_ekstresi_sayisi: int = 0
    kart_satiri_sayisi: int = 0
    kart_taksit_plani_sayisi: int = 0
    kart_taksiti_sayisi: int = 0
    kart_taksit_yansimasi_sayisi: int = 0
    kart_odeme_sayisi: int = 0
    bordro_eslesmesi_sayisi: int = 0
    yetim_fk_sayisi: int = 0
    uuid_set_hashleri: dict[str, str] = field(default_factory=dict)
    api_mutabakati: bool = False


def _uuid_hash(values: list[object]) -> str:
    return hashlib.sha256("\n".join(sorted(str(value) for value in values)).encode()).hexdigest()


def _migration_user_id(target: Session) -> int:
    value = target.scalar(
        select(Kullanici.id).where(
            Kullanici.kullanici_adi == "migration", Kullanici.kullanici_turu == "SISTEM"
        )
    )
    if value is None:
        raise KaynakIslemAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(value)


def _normalized_description(value: str | None) -> str:
    ascii_value = (
        unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode().casefold()
    )
    return re.sub(r"[^a-z0-9]+", "", ascii_value)


def _decimal(value: object | None) -> Decimal | None:
    if value is None or value == "":
        return None
    return Decimal(str(value))


def _catalog_time(value: datetime) -> str:
    aware = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    return aware.astimezone(UTC).isoformat()


def _source_rows(
    source: Session,
) -> tuple[list[KaynakDosya], list[KaynakIsleme], list[KaynakKayit]]:
    files = list(source.scalars(select(KaynakDosya).order_by(KaynakDosya.id)))
    processing = list(source.scalars(select(KaynakIsleme).order_by(KaynakIsleme.id)))
    records = list(source.scalars(select(KaynakKayit).order_by(KaynakKayit.id)))
    if not files or not processing or not records:
        raise KaynakIslemAktarimHatasi("Kaynak belge zinciri bos veya migration oncesi")
    return files, processing, records


def _copy_source_chain(
    source: Session, target: Session, creator_id: int, inserted: dict[str, int]
) -> tuple[dict[int, KaynakDosya], dict[int, KaynakIsleme], dict[int, KaynakKayit]]:
    files, processing_rows, records = _source_rows(source)
    file_map: dict[int, KaynakDosya] = {}
    for row in files:
        target_row = target.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == row.sha256))
        if target_row is None:
            target_row = KaynakDosya(
                sha256=row.sha256,
                orijinal_ad=row.orijinal_ad,
                saklanan_yol=row.saklanan_yol,
                kaynak_turu=row.kaynak_turu,
                mime_turu=row.mime_turu,
                boyut_bayt=row.boyut_bayt,
                durum=row.durum,
                parser_adi=row.parser_adi,
                parser_surumu=row.parser_surumu,
                uuid=row.uuid,
                olusturulma_zamani=row.olusturulma_zamani,
                islenme_zamani=row.islenme_zamani,
                hata_ozeti=row.hata_ozeti,
            )
            target.add(target_row)
            target.flush()
            inserted["kaynak_dosya"] += 1
        elif target_row.uuid != row.uuid:
            raise KaynakIslemAktarimHatasi("Kaynak dosya UUID/hash kimligi uyusmuyor")
        file_map[row.id] = target_row

    processing_map: dict[int, KaynakIsleme] = {}
    for row in processing_rows:
        target_row = target.scalar(select(KaynakIsleme).where(KaynakIsleme.uuid == row.uuid))
        if target_row is None:
            previous_id = processing_map[row.onceki_isleme_id].id if row.onceki_isleme_id else None
            target_row = KaynakIsleme(
                kaynak_dosya_id=file_map[row.kaynak_dosya_id].id,
                onceki_isleme_id=previous_id,
                isleyici_adi=row.isleyici_adi,
                isleyici_surumu=row.isleyici_surumu,
                deneme_no=row.deneme_no,
                calistirici_turu=row.calistirici_turu,
                durum=row.durum,
                baslama_zamani=row.baslama_zamani,
                bitis_zamani=row.bitis_zamani,
                hata_kodu=row.hata_kodu,
                hata_ozeti=row.hata_ozeti,
                uuid=row.uuid,
                olusturulma_zamani=row.olusturulma_zamani,
                olusturan_kullanici_id=creator_id,
            )
            target.add(target_row)
            target.flush()
            inserted["kaynak_isleme"] += 1
        processing_map[row.id] = target_row

    record_map: dict[int, KaynakKayit] = {}
    for row in records:
        target_row = target.scalar(select(KaynakKayit).where(KaynakKayit.uuid == row.uuid))
        if target_row is None:
            target_row = KaynakKayit(
                kaynak_dosya_id=file_map[row.kaynak_dosya_id].id,
                kaynak_isleme_id=processing_map[row.kaynak_isleme_id].id,
                sira_no=row.sira_no,
                ham_metin=row.ham_metin,
                ham_veri=row.ham_veri,
                islem_zamani=row.islem_zamani,
                tutar=row.tutar,
                para_birimi=row.para_birimi,
                aciklama=row.aciklama,
                gonderen=row.gonderen,
                kaynak_hesap_referansi=row.kaynak_hesap_referansi,
                kayit_turu=row.kayit_turu,
                uuid=row.uuid,
                olusturulma_zamani=row.olusturulma_zamani,
            )
            target.add(target_row)
            target.flush()
            inserted["kaynak_kayit"] += 1
        record_map[row.id] = target_row
    return file_map, processing_map, record_map


def _product_map(source: Session, target: Session) -> dict[int, FinansalUrun]:
    source_accounts = list(source.scalars(select(Hesap).order_by(Hesap.id)))
    products = list(target.scalars(select(FinansalUrun)))
    by_code = {row.urun_kodu: row for row in products}
    return {
        account.id: by_code[f"LEGACY_HESAP_{account.id:04d}"]
        for account in source_accounts
        if f"LEGACY_HESAP_{account.id:04d}" in by_code
    }


def _leg_spec(
    transaction: Islem,
    account_id: int | None,
    product_map: dict[int, FinansalUrun],
    *,
    source_side: bool,
) -> tuple[int | None, str, str]:
    product = product_map.get(account_id) if account_id is not None else None
    if product is None:
        if transaction.tur == "GIDER":
            return None, "GIDER_ETKISI", "ARTIS"
        if transaction.tur == "GELIR":
            return None, "GELIR_ETKISI", "ARTIS"
        if transaction.tur == "IADE":
            return None, "GIDER_ETKISI", "AZALIS"
        return None, "HARICI", "AZALIS" if source_side else "ARTIS"
    if product.urun_turu in {"KART_HESABI", "KREDI"}:
        return product.id, "BORC", "ARTIS" if source_side else "AZALIS"
    return product.id, "VARLIK", "AZALIS" if source_side else "ARTIS"


def _copy_transactions(
    source: Session,
    target: Session,
    creator_id: int,
    record_map: dict[int, KaynakKayit],
    inserted: dict[str, int],
) -> tuple[dict[int, Islem], dict[int, list[IslemKaynagi]]]:
    product_map = _product_map(source, target)
    transaction_map: dict[int, Islem] = {}
    for row in source.scalars(select(Islem).order_by(Islem.id)):
        target_row = target.scalar(select(Islem).where(Islem.uuid == row.uuid))
        if target_row is None:
            target_row = Islem(
                tur=row.tur,
                durum=row.durum,
                duzelttigi_islem_id=None,
                islem_zamani=row.islem_zamani,
                tutar=row.tutar,
                para_birimi=row.para_birimi,
                aciklama=row.aciklama,
                kaynak_hesap_id=None,
                hedef_hesap_id=None,
                isyeri_id=None,
                kategori_id=None,
                raporlama_disi=row.raporlama_disi,
                uuid=row.uuid,
                olusturulma_zamani=row.olusturulma_zamani,
                guncellenme_zamani=row.guncellenme_zamani,
                olusturan_kullanici_id=creator_id,
                guncelleyen_kullanici_id=None,
                versiyon_no=row.versiyon_no,
            )
            target.add(target_row)
            target.flush()
            inserted["islem"] += 1
        transaction_map[row.id] = target_row
        if (
            target.scalar(
                select(func.count())
                .select_from(IslemAyagi)
                .where(IslemAyagi.islem_id == target_row.id)
            )
            == 0
        ):
            specs = [
                _leg_spec(row, row.kaynak_hesap_id, product_map, source_side=True),
                _leg_spec(row, row.hedef_hesap_id, product_map, source_side=False),
            ]
            for sequence, (product_id, leg_type, direction) in enumerate(specs, start=1):
                target.add(
                    IslemAyagi(
                        islem_id=target_row.id,
                        finansal_urun_id=product_id,
                        kisi_borc_iliskisi_id=None,
                        sira_no=sequence,
                        ayak_turu=leg_type,
                        yon=direction,
                        tutar=row.tutar,
                        para_birimi=row.para_birimi,
                        aciklama=None,
                        uuid=uuid_lib.uuid5(AYAK_NAMESPACE, f"{row.uuid}:{sequence}"),
                        olusturan_kullanici_id=creator_id,
                    )
                )
                inserted["islem_ayagi"] += 1

    links_by_source_transaction: dict[int, list[IslemKaynagi]] = defaultdict(list)
    for row in source.scalars(select(IslemKaynagi).order_by(IslemKaynagi.id)):
        target_row = target.scalar(select(IslemKaynagi).where(IslemKaynagi.uuid == row.uuid))
        if target_row is None:
            target_row = IslemKaynagi(
                islem_id=transaction_map[row.islem_id].id,
                kaynak_kayit_id=record_map[row.kaynak_kayit_id].id,
                bag_turu=row.bag_turu,
                eslesen_tutar=row.eslesen_tutar,
                guven_skoru=row.guven_skoru,
                birincil_mi=row.birincil_mi,
                algoritma_surumu=row.algoritma_surumu,
                karar_kullanici_id=None,
                uuid=row.uuid,
                olusturulma_zamani=row.olusturulma_zamani,
                olusturan_kullanici_id=creator_id,
            )
            target.add(target_row)
            target.flush()
            inserted["islem_kaynagi"] += 1
        links_by_source_transaction[row.islem_id].append(target_row)
    return transaction_map, links_by_source_transaction


def _institution_key(code: str) -> str:
    normalized = re.sub(r"[^A-Z0-9]", "", code.upper())
    if "HALKBANK" in normalized:
        return "halkbank"
    if "ISBANKASI" in normalized:
        return "isbankasi"
    return normalized.casefold()


def _reference_products(target: Session) -> dict[tuple[str, str, str], FinansalUrun]:
    rows = target.execute(
        select(FinansalUrunReferansi, FinansalUrun, Kurum)
        .join(FinansalUrun, FinansalUrun.id == FinansalUrunReferansi.finansal_urun_id)
        .join(Kurum, Kurum.id == FinansalUrun.kurum_id)
    )
    result: dict[tuple[str, str, str], FinansalUrun] = {}
    for reference, product, institution in rows:
        expected_type = {
            "HESAP_SONU": "BANKA_HESABI",
            "KART_SONU": "KART_HESABI",
        }.get(reference.referans_turu)
        if expected_type is None or product.urun_turu != expected_type:
            continue
        key = (
            _institution_key(institution.kurum_kodu),
            reference.referans_turu,
            reference.referans_sonu,
        )
        if key in result and result[key].id != product.id:
            raise KaynakIslemAktarimHatasi("Maskeli finansal urun referansi tekil degil")
        result[key] = product
    return result


def _statement_records(source: Session, file_id: int) -> list[KaynakKayit]:
    return list(
        source.scalars(
            select(KaynakKayit)
            .where(KaynakKayit.kaynak_dosya_id == file_id, KaynakKayit.islem_zamani.is_not(None))
            .order_by(KaynakKayit.sira_no)
        )
    )


def _copy_statements(
    source: Session,
    target: Session,
    creator_id: int,
    file_map: dict[int, KaynakDosya],
    record_map: dict[int, KaynakKayit],
    inserted: dict[str, int],
) -> tuple[dict[int, KartEkstresiSatiri], dict[int, KartHesabi]]:
    references = _reference_products(target)
    bank_by_product = {row.finansal_urun_id: row for row in target.scalars(select(BankaHesabi))}
    card_by_product = {row.finansal_urun_id: row for row in target.scalars(select(KartHesabi))}
    card_line_map: dict[int, KartEkstresiSatiri] = {}
    card_account_by_record: dict[int, KartHesabi] = {}
    source_transactions_by_record = {
        link.kaynak_kayit_id: transaction
        for link, transaction in source.execute(
            select(IslemKaynagi, Islem).join(Islem, Islem.id == IslemKaynagi.islem_id)
        )
    }
    source_transaction_type = {
        record_id: transaction.tur
        for record_id, transaction in source_transactions_by_record.items()
    }
    legacy_products = _product_map(source, target)

    def infer_product(records: list[KaynakKayit], expected_type: str) -> FinansalUrun | None:
        candidates: Counter[int] = Counter()
        products_by_id: dict[int, FinansalUrun] = {}
        for record in records:
            transaction = source_transactions_by_record.get(record.id)
            if transaction is None:
                continue
            matched_in_record: set[int] = set()
            for account_id in (transaction.kaynak_hesap_id, transaction.hedef_hesap_id):
                product = legacy_products.get(account_id) if account_id is not None else None
                if product is not None and product.urun_turu == expected_type:
                    matched_in_record.add(product.id)
                    products_by_id[product.id] = product
            candidates.update(matched_in_record)
        if not candidates:
            return None
        ranked = candidates.most_common(2)
        if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
            return None
        return products_by_id[ranked[0][0]]

    for source_file in source.scalars(select(KaynakDosya).order_by(KaynakDosya.id)):
        records = _statement_records(source, source_file.id)
        if not records:
            continue
        if source_file.kaynak_turu in BANK_STATEMENT_TYPES:
            institution_key = source_file.kaynak_turu.split("_", maxsplit=1)[0]
            suffixes = {
                str(row.ham_veri.get("hesap_sonu"))
                for row in records
                if row.ham_veri.get("hesap_sonu")
            }
            products = {
                references[(institution_key, "HESAP_SONU", suffix)]
                for suffix in suffixes
                if (institution_key, "HESAP_SONU", suffix) in references
            }
            if not products:
                inferred = infer_product(records, "BANKA_HESABI")
                products = {inferred} if inferred is not None else set()
            if len(products) != 1:
                raise KaynakIslemAktarimHatasi("Hesap ekstresi tek banka hesabina baglanamadi")
            product = products.pop()
            bank_account = bank_by_product.get(product.id)
            if bank_account is None:
                raise KaynakIslemAktarimHatasi("Hesap ekstresi banka alt tipini bulamadi")
            dates = [row.islem_zamani for row in records if row.islem_zamani]
            statement_uuid = uuid_lib.uuid5(HESAP_EKSTRE_NAMESPACE, str(source_file.uuid))
            statement = target.scalar(
                select(HesapEkstresi).where(HesapEkstresi.uuid == statement_uuid)
            )
            if statement is None:
                statement = HesapEkstresi(
                    banka_hesabi_id=bank_account.id,
                    kaynak_dosya_id=file_map[source_file.id].id,
                    yerine_gectigi_ekstre_id=None,
                    donem_baslangic_tarihi=min(dates).date(),
                    donem_bitis_tarihi=max(dates).date(),
                    acilis_bakiyesi=None,
                    kapanis_bakiyesi=_decimal(records[-1].ham_veri.get("bakiye")),
                    para_birimi=product.para_birimi,
                    revizyon_no=1,
                    durum="ONAYLANDI",
                    uuid=statement_uuid,
                    olusturan_kullanici_id=creator_id,
                )
                target.add(statement)
                target.flush()
                inserted["hesap_ekstresi"] += 1
            for row in records:
                line_uuid = uuid_lib.uuid5(HESAP_SATIR_NAMESPACE, str(row.uuid))
                if (
                    target.scalar(
                        select(HesapEkstresiSatiri.id).where(HesapEkstresiSatiri.uuid == line_uuid)
                    )
                    is None
                ):
                    direction = str(row.ham_veri.get("yon", "")).upper()
                    target.add(
                        HesapEkstresiSatiri(
                            hesap_ekstresi_id=statement.id,
                            kaynak_kayit_id=record_map[row.id].id,
                            sira_no=row.sira_no,
                            islem_zamani=row.islem_zamani,
                            valor_tarihi=None,
                            yon="BORC" if direction in {"CIKIS", "BORC"} else "ALACAK",
                            tutar=abs(row.tutar or Decimal("0")),
                            bakiye=_decimal(row.ham_veri.get("bakiye")),
                            banka_islem_kodu=row.ham_veri.get("islem_kodu"),
                            aciklama=row.aciklama,
                            uuid=line_uuid,
                            olusturan_kullanici_id=creator_id,
                        )
                    )
                    inserted["hesap_satiri"] += 1
        elif source_file.kaynak_turu in CARD_STATEMENT_TYPES:
            institution_key = source_file.kaynak_turu.split("_", maxsplit=1)[0]
            suffixes = {
                str(row.ham_veri.get("kart_sonu"))
                for row in records
                if row.ham_veri.get("kart_sonu")
            }
            products = {
                references[(institution_key, "KART_SONU", suffix)]
                for suffix in suffixes
                if (institution_key, "KART_SONU", suffix) in references
            }
            if not products:
                inferred = infer_product(records, "KART_HESABI")
                products = {inferred} if inferred is not None else set()
            if len(products) != 1:
                raise KaynakIslemAktarimHatasi("Kart ekstresi tek kart hesabina baglanamadi")
            product = products.pop()
            card_account = card_by_product.get(product.id)
            if card_account is None:
                raise KaynakIslemAktarimHatasi("Kart ekstresi kart hesabi alt tipini bulamadi")
            dates = [row.islem_zamani for row in records if row.islem_zamani]
            statement_uuid = uuid_lib.uuid5(KART_EKSTRE_NAMESPACE, str(source_file.uuid))
            statement = target.scalar(
                select(KartEkstresi).where(KartEkstresi.uuid == statement_uuid)
            )
            if statement is None:
                statement = KartEkstresi(
                    kart_hesabi_id=card_account.id,
                    kaynak_dosya_id=file_map[source_file.id].id,
                    yerine_gectigi_ekstre_id=None,
                    donem=max(dates).strftime("%Y-%m"),
                    hesap_kesim_tarihi=None,
                    son_odeme_tarihi=None,
                    onceki_donem_borcu=None,
                    harcama_toplami=None,
                    iade_toplami=None,
                    odeme_toplami=None,
                    faiz_toplami=None,
                    ucret_toplami=None,
                    vergi_toplami=None,
                    donem_borcu=None,
                    asgari_odeme=None,
                    para_birimi=product.para_birimi,
                    revizyon_no=1,
                    durum="ONAYLANDI",
                    uuid=statement_uuid,
                    olusturan_kullanici_id=creator_id,
                )
                target.add(statement)
                target.flush()
                inserted["kart_ekstresi"] += 1
            for row in records:
                transaction_type = source_transaction_type.get(row.id)
                line_type = {
                    "KART_HARCAMASI": "HARCAMA",
                    "KART_IADESI": "IADE",
                    "KART_ODEMESI": "ODEME",
                }.get(row.kayit_turu)
                if line_type is None:
                    line_type = "ODEME" if transaction_type == "TRANSFER" else "IADE"
                line_uuid = uuid_lib.uuid5(KART_SATIR_NAMESPACE, str(row.uuid))
                line = target.scalar(
                    select(KartEkstresiSatiri).where(KartEkstresiSatiri.uuid == line_uuid)
                )
                if line is None:
                    line = KartEkstresiSatiri(
                        kart_ekstresi_id=statement.id,
                        kaynak_kayit_id=record_map[row.id].id,
                        sira_no=row.sira_no,
                        islem_zamani=row.islem_zamani,
                        satir_turu=line_type,
                        tutar=abs(row.tutar or Decimal("0")),
                        para_birimi=row.para_birimi,
                        taksit_sirasi=row.ham_veri.get("taksit_sirasi"),
                        toplam_taksit=row.ham_veri.get("taksit_sayisi"),
                        aciklama=row.aciklama,
                        uuid=line_uuid,
                        olusturan_kullanici_id=creator_id,
                    )
                    target.add(line)
                    target.flush()
                    inserted["kart_satiri"] += 1
                card_line_map[row.id] = line
                card_account_by_record[row.id] = card_account
    return card_line_map, card_account_by_record


def _copy_card_installments(
    source: Session,
    target: Session,
    creator_id: int,
    record_map: dict[int, KaynakKayit],
    card_line_map: dict[int, KartEkstresiSatiri],
    card_account_by_record: dict[int, KartHesabi],
    inserted: dict[str, int],
) -> None:
    groups: dict[tuple[int, int, str, Decimal], list[KaynakKayit]] = defaultdict(list)
    for row in source.scalars(
        select(KaynakKayit).where(KaynakKayit.kayit_turu == "KART_HARCAMASI")
    ):
        sequence = row.ham_veri.get("taksit_sirasi")
        total = row.ham_veri.get("taksit_sayisi")
        if (
            row.id in card_line_map
            and isinstance(sequence, int)
            and isinstance(total, int)
            and total > 1
            and 1 <= sequence <= total
            and row.tutar is not None
            and row.islem_zamani is not None
        ):
            groups[
                (
                    card_account_by_record[row.id].id,
                    total,
                    _normalized_description(row.aciklama),
                    abs(row.tutar),
                )
            ].append(row)
    for (card_account_id, total, _description, _amount), rows in groups.items():
        rows.sort(key=lambda row: (row.islem_zamani, row.id))
        by_sequence = {int(row.ham_veri["taksit_sirasi"]): row for row in rows}
        if 1 not in by_sequence or len(by_sequence) != len(rows):
            continue
        first = by_sequence[1]
        plan_uuid = uuid_lib.uuid5(TAKSIT_PLAN_NAMESPACE, str(first.uuid))
        plan = target.scalar(select(KartTaksitPlani).where(KartTaksitPlani.uuid == plan_uuid))
        if plan is None:
            plan = KartTaksitPlani(
                kart_hesabi_id=card_account_id,
                kart_id=None,
                kaynak_kayit_id=record_map[first.id].id,
                isyeri_id=None,
                islem_tarihi=first.islem_zamani,
                orijinal_tutar=None,
                toplam_taksit=total,
                durum="TAMAMLANDI" if len(rows) == total else "AKTIF",
                uuid=plan_uuid,
                olusturan_kullanici_id=creator_id,
            )
            target.add(plan)
            target.flush()
            inserted["kart_taksit_plani"] += 1
        for sequence, row in by_sequence.items():
            installment_uuid = uuid_lib.uuid5(TAKSIT_NAMESPACE, f"{plan_uuid}:{sequence}")
            installment = target.scalar(
                select(KartTaksiti).where(KartTaksiti.uuid == installment_uuid)
            )
            if installment is None:
                installment = KartTaksiti(
                    kart_taksit_plani_id=plan.id,
                    sira_no=sequence,
                    beklenen_donem=row.islem_zamani.strftime("%Y-%m"),
                    vade_tarihi=None,
                    beklenen_tutar=abs(row.tutar),
                    uuid=installment_uuid,
                    olusturan_kullanici_id=creator_id,
                )
                target.add(installment)
                target.flush()
                inserted["kart_taksiti"] += 1
            reflection_uuid = uuid_lib.uuid5(TAKSIT_YANSIMA_NAMESPACE, str(row.uuid))
            if (
                target.scalar(
                    select(KartTaksitYansimasi.id).where(
                        KartTaksitYansimasi.uuid == reflection_uuid
                    )
                )
                is None
            ):
                target.add(
                    KartTaksitYansimasi(
                        kart_taksiti_id=installment.id,
                        kart_ekstresi_satiri_id=card_line_map[row.id].id,
                        yansiyan_tutar=abs(row.tutar),
                        mutabakat_durumu="ONAYLANDI",
                        uuid=reflection_uuid,
                        olusturan_kullanici_id=creator_id,
                    )
                )
                inserted["kart_taksit_yansimasi"] += 1


def _copy_card_payments(
    source: Session,
    target: Session,
    creator_id: int,
    transaction_map: dict[int, Islem],
    record_map: dict[int, KaynakKayit],
    inserted: dict[str, int],
) -> None:
    product_map = _product_map(source, target)
    card_by_product = {row.finansal_urun_id: row for row in target.scalars(select(KartHesabi))}
    links = defaultdict(list)
    for row in source.scalars(select(IslemKaynagi).order_by(IslemKaynagi.id)):
        links[row.islem_id].append(row)
    for row in source.scalars(select(Islem).where(Islem.tur == "TRANSFER").order_by(Islem.id)):
        product = product_map.get(row.hedef_hesap_id) if row.hedef_hesap_id else None
        card_account = card_by_product.get(product.id) if product else None
        if card_account is None:
            continue
        source_links = links[row.id]
        payment_record = next(
            (
                link
                for link in source_links
                if source.get(KaynakKayit, link.kaynak_kayit_id).kayit_turu
                in {"KART_ODEMESI", "KART_ALACAK_HAREKETI"}
            ),
            None,
        )
        payment_uuid = uuid_lib.uuid5(KART_ODEME_NAMESPACE, str(row.uuid))
        if (
            target.scalar(
                select(KartHesabiOdemesi.id).where(KartHesabiOdemesi.uuid == payment_uuid)
            )
            is None
        ):
            target.add(
                KartHesabiOdemesi(
                    kart_hesabi_id=card_account.id,
                    islem_id=transaction_map[row.id].id,
                    kaynak_kayit_id=record_map[payment_record.kaynak_kayit_id].id
                    if payment_record
                    else None,
                    odeme_tarihi=row.islem_zamani.date(),
                    odeme_tutari=row.tutar,
                    para_birimi=row.para_birimi,
                    mutabakat_durumu="ONAYLANDI",
                    uuid=payment_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["kart_hesabi_odemesi"] += 1


def _copy_payroll_matches(
    source: Session,
    target: Session,
    creator_id: int,
    transaction_map: dict[int, Islem],
    record_map: dict[int, KaynakKayit],
    inserted: dict[str, int],
) -> None:
    source_links = defaultdict(list)
    for link in source.scalars(select(IslemKaynagi).order_by(IslemKaynagi.id)):
        source_links[link.islem_id].append(link)
    source_transactions = list(source.scalars(select(Islem).where(Islem.tur == "GELIR")))
    target_payrolls = {
        row.donem_tarihi.strftime("%Y-%m"): row for row in target.scalars(select(BordroKaydi))
    }
    for payroll in source.scalars(select(Bordro).order_by(Bordro.id)):
        candidates = [
            row
            for row in source_transactions
            if row.islem_zamani.strftime("%Y-%m") == payroll.donem
            and row.tutar == payroll.toplam_odenen
        ]
        target_payroll = target_payrolls.get(payroll.donem)
        if len(candidates) != 1 or target_payroll is None:
            continue
        transaction = candidates[0]
        primary_link = next(
            (row for row in source_links[transaction.id] if row.birincil_mi),
            source_links[transaction.id][0] if source_links[transaction.id] else None,
        )
        match_uuid = uuid_lib.uuid5(BORDRO_ESLESME_NAMESPACE, str(transaction.uuid))
        if (
            target.scalar(
                select(BordroOdemeEslesmesi.id).where(BordroOdemeEslesmesi.uuid == match_uuid)
            )
            is None
        ):
            target.add(
                BordroOdemeEslesmesi(
                    bordro_kaydi_id=target_payroll.id,
                    islem_id=transaction_map[transaction.id].id,
                    kaynak_kayit_id=record_map[primary_link.kaynak_kayit_id].id
                    if primary_link
                    else None,
                    eslesen_tutar=transaction.tutar,
                    mutabakat_durumu="ONAYLANDI",
                    eslesme_nedeni="Ayni donem ve bire bir net odeme tutari",
                    uuid=match_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            inserted["bordro_odeme_eslesmesi"] += 1


def _counts(target: Session) -> dict[str, int]:
    tables = {
        "kaynak_dosya": KaynakDosya,
        "kaynak_isleme": KaynakIsleme,
        "kaynak_kayit": KaynakKayit,
        "islem": Islem,
        "islem_kaynagi": IslemKaynagi,
        "islem_ayagi": IslemAyagi,
        "hesap_ekstresi": HesapEkstresi,
        "hesap_satiri": HesapEkstresiSatiri,
        "kart_ekstresi": KartEkstresi,
        "kart_satiri": KartEkstresiSatiri,
        "kart_taksit_plani": KartTaksitPlani,
        "kart_taksiti": KartTaksiti,
        "kart_taksit_yansimasi": KartTaksitYansimasi,
        "kart_hesabi_odemesi": KartHesabiOdemesi,
        "bordro_odeme_eslesmesi": BordroOdemeEslesmesi,
    }
    return {
        name: int(target.scalar(select(func.count()).select_from(model)) or 0)
        for name, model in tables.items()
    }


def verify_source_transactions(source: Session, target: Session) -> KaynakIslemAktarimSonucu:
    source_counts = {
        "kaynak_dosya": int(source.scalar(select(func.count()).select_from(KaynakDosya)) or 0),
        "kaynak_isleme": int(source.scalar(select(func.count()).select_from(KaynakIsleme)) or 0),
        "kaynak_kayit": int(source.scalar(select(func.count()).select_from(KaynakKayit)) or 0),
        "islem": int(source.scalar(select(func.count()).select_from(Islem)) or 0),
        "islem_kaynagi": int(source.scalar(select(func.count()).select_from(IslemKaynagi)) or 0),
    }
    counts = _counts(target)
    identity_models = {
        "kaynak_dosya": KaynakDosya,
        "kaynak_isleme": KaynakIsleme,
        "kaynak_kayit": KaynakKayit,
        "islem": Islem,
        "islem_kaynagi": IslemKaynagi,
    }
    for name, model in identity_models.items():
        source_uuids = set(source.scalars(select(model.uuid)))
        target_uuids = set(target.scalars(select(model.uuid)))
        if not source_uuids <= target_uuids:
            raise KaynakIslemAktarimHatasi(f"{name} UUID kapsami hedefte eksik")
    if (
        counts["islem"] != source_counts["islem"]
        or counts["islem_kaynagi"] != source_counts["islem_kaynagi"]
    ):
        raise KaynakIslemAktarimHatasi("Canonical islem veya kanit baginda kapsam farki var")
    if counts["islem_ayagi"] != source_counts["islem"] * 2:
        raise KaynakIslemAktarimHatasi("Her canonical islem iki sunum ayagina acilmadi")

    def catalog(session: Session) -> list[tuple[str, str, str, Decimal, str]]:
        return [
            (str(row.uuid), row.tur, _catalog_time(row.islem_zamani), row.tutar, row.para_birimi)
            for row in session.scalars(select(Islem).order_by(Islem.uuid))
        ]

    source_catalog = catalog(source)
    target_catalog = catalog(target)
    api_equal = source_catalog == target_catalog
    orphan_count = int(
        target.execute(
            text(
                "SELECT (SELECT count(*) FROM kaynak_kayit r LEFT JOIN kaynak_dosya f "
                "ON f.id=r.kaynak_dosya_id LEFT JOIN kaynak_isleme p "
                "ON p.id=r.kaynak_isleme_id WHERE f.id IS NULL OR p.id IS NULL) + "
                "(SELECT count(*) FROM islem_kaynagi l LEFT JOIN islem i ON i.id=l.islem_id "
                "LEFT JOIN kaynak_kayit r ON r.id=l.kaynak_kayit_id "
                "WHERE i.id IS NULL OR r.id IS NULL) + "
                "(SELECT count(*) FROM islem_ayagi a LEFT JOIN islem i ON i.id=a.islem_id "
                "WHERE i.id IS NULL)"
            )
        ).scalar_one()
    )
    if orphan_count or not api_equal:
        raise KaynakIslemAktarimHatasi(
            f"Kaynak/canonical mutabakati basarisiz: yetim={orphan_count}, katalog_esit={api_equal}"
        )
    transaction_uuids = list(target.scalars(select(Islem.uuid)))
    return KaynakIslemAktarimSonucu(
        kaynak_dosya_sayisi=counts["kaynak_dosya"],
        kaynak_isleme_sayisi=counts["kaynak_isleme"],
        kaynak_kayit_sayisi=counts["kaynak_kayit"],
        islem_sayisi=counts["islem"],
        islem_kaynagi_sayisi=counts["islem_kaynagi"],
        islem_ayagi_sayisi=counts["islem_ayagi"],
        hesap_ekstresi_sayisi=counts["hesap_ekstresi"],
        hesap_satiri_sayisi=counts["hesap_satiri"],
        kart_ekstresi_sayisi=counts["kart_ekstresi"],
        kart_satiri_sayisi=counts["kart_satiri"],
        kart_taksit_plani_sayisi=counts["kart_taksit_plani"],
        kart_taksiti_sayisi=counts["kart_taksiti"],
        kart_taksit_yansimasi_sayisi=counts["kart_taksit_yansimasi"],
        kart_odeme_sayisi=counts["kart_hesabi_odemesi"],
        bordro_eslesmesi_sayisi=counts["bordro_odeme_eslesmesi"],
        yetim_fk_sayisi=orphan_count,
        uuid_set_hashleri={"islem": _uuid_hash(transaction_uuids)},
        api_mutabakati=api_equal,
    )


def transfer_source_transactions(
    source: Session,
    target: Session,
    *,
    fail_after: int | None = None,
) -> KaynakIslemAktarimSonucu:
    creator_id = _migration_user_id(target)
    inserted = {
        "kaynak_dosya": 0,
        "kaynak_isleme": 0,
        "kaynak_kayit": 0,
        "islem": 0,
        "islem_kaynagi": 0,
        "islem_ayagi": 0,
        "hesap_ekstresi": 0,
        "hesap_satiri": 0,
        "kart_ekstresi": 0,
        "kart_satiri": 0,
        "kart_taksit_plani": 0,
        "kart_taksiti": 0,
        "kart_taksit_yansimasi": 0,
        "kart_hesabi_odemesi": 0,
        "bordro_odeme_eslesmesi": 0,
    }

    def checkpoint() -> None:
        if fail_after is not None and sum(inserted.values()) >= fail_after:
            raise KaynakIslemAktarimHatasi("Kaynak islem hata enjeksiyonunda durduruldu")

    file_map, _processing_map, record_map = _copy_source_chain(source, target, creator_id, inserted)
    checkpoint()
    transaction_map, _links = _copy_transactions(source, target, creator_id, record_map, inserted)
    checkpoint()
    card_line_map, card_account_by_record = _copy_statements(
        source, target, creator_id, file_map, record_map, inserted
    )
    checkpoint()
    _copy_card_installments(
        source,
        target,
        creator_id,
        record_map,
        card_line_map,
        card_account_by_record,
        inserted,
    )
    _copy_card_payments(source, target, creator_id, transaction_map, record_map, inserted)
    _copy_payroll_matches(source, target, creator_id, transaction_map, record_map, inserted)
    target.flush()
    result = verify_source_transactions(source, target)
    result.eklenen = inserted
    return result
