from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import KaynakDosya
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kisi_borcu.models import (
    DegerBirimi,
    KisiBorcDegerlemeGoruntusu,
    KisiBorcIliskisi,
    KisiBorcKullandirimi,
    KisiBorcOdemeOlayi,
)
from akilli_kasa.kisi_borcu.service import kisi_borcu_ozetleri


class PilotAktarimHatasi(RuntimeError):
    """Pilot kapsam veya mutabakat ihlalini bildirir."""


@dataclass
class PilotAktarimSonucu:
    eklenen: dict[str, int] = field(default_factory=dict)
    kaynak_sayilari: dict[str, int] = field(default_factory=dict)
    hedef_sayilari: dict[str, int] = field(default_factory=dict)
    uuid_set_hashleri: dict[str, str] = field(default_factory=dict)
    yetim_fk_sayisi: int = 0
    api_mutabakati: bool = False


def _uuid_hash(values: Iterable[object]) -> str:
    content = "\n".join(sorted(str(value) for value in values)).encode()
    return hashlib.sha256(content).hexdigest()


def _count(session: Session, model: type[object]) -> int:
    return int(session.scalar(select(func.count()).select_from(model)) or 0)


def _creator_map(source: Session, target: Session, source_id: int | None) -> int | None:
    if source_id is None:
        return None
    source_user = source.get(Kullanici, source_id)
    if source_user is None:
        raise PilotAktarimHatasi("Kaynak audit kullanicisi bulunamadi")
    target_id = target.scalar(select(Kullanici.id).where(Kullanici.uuid == source_user.uuid))
    if target_id is None:
        raise PilotAktarimHatasi("Hedef audit kullanicisi bulunamadi")
    return int(target_id)


def _increment(result: PilotAktarimSonucu, table: str) -> None:
    result.eklenen[table] = result.eklenen.get(table, 0) + 1


def _source_file_map(source: Session, target: Session, source_id: int | None) -> int | None:
    if source_id is None:
        return None
    source_file = source.get(KaynakDosya, source_id)
    if source_file is None:
        raise PilotAktarimHatasi("Kaynak dosya bagi bulunamadi")
    target_file = target.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == source_file.sha256))
    if target_file is None:
        target_file = KaynakDosya(
            sha256=source_file.sha256,
            orijinal_ad=source_file.orijinal_ad,
            saklanan_yol=source_file.saklanan_yol,
            kaynak_turu=source_file.kaynak_turu,
            mime_turu=source_file.mime_turu,
            boyut_bayt=source_file.boyut_bayt,
            durum=source_file.durum,
            parser_adi=source_file.parser_adi,
            parser_surumu=source_file.parser_surumu,
            olusturulma_zamani=source_file.olusturulma_zamani,
            islenme_zamani=source_file.islenme_zamani,
            hata_ozeti=source_file.hata_ozeti,
            uuid=source_file.uuid,
        )
        target.add(target_file)
        target.flush()
    return target_file.id


def _person_map(
    source: Session,
    target: Session,
    source_person_id: int,
    result: PilotAktarimSonucu,
) -> int:
    source_person = source.get(Kisi, source_person_id)
    if source_person is None:
        raise PilotAktarimHatasi("Kaynak kisi bagi bulunamadi")
    target_person = target.scalar(select(Kisi).where(Kisi.uuid == source_person.uuid))
    creator_id = _creator_map(source, target, source_person.olusturan_kullanici_id)
    updater_id = _creator_map(source, target, source_person.guncelleyen_kullanici_id)
    if target_person is None:
        target_person = Kisi(
            ad=source_person.ad,
            ikinci_ad=source_person.ikinci_ad,
            soyad=source_person.soyad,
            tercih_edilen_ad=source_person.tercih_edilen_ad,
            dogum_tarihi=source_person.dogum_tarihi,
            aciklama=source_person.aciklama,
            uuid=source_person.uuid,
            olusturulma_zamani=source_person.olusturulma_zamani,
            olusturan_kullanici_id=creator_id,
            guncellenme_zamani=source_person.guncellenme_zamani,
            guncelleyen_kullanici_id=updater_id,
            versiyon_no=source_person.versiyon_no,
        )
        target.add(target_person)
        target.flush()
        _increment(result, "kisi")
    elif (
        target_person.ad,
        target_person.ikinci_ad,
        target_person.soyad,
        target_person.tercih_edilen_ad,
        target_person.dogum_tarihi,
    ) != (
        source_person.ad,
        source_person.ikinci_ad,
        source_person.soyad,
        source_person.tercih_edilen_ad,
        source_person.dogum_tarihi,
    ):
        raise PilotAktarimHatasi("Ayni UUID icin kisi verisi farkli")
    return target_person.id


def _unit_map(source: Session, target: Session, source_unit_id: int) -> int:
    source_unit = source.get(DegerBirimi, source_unit_id)
    if source_unit is None:
        raise PilotAktarimHatasi("Kaynak deger birimi bulunamadi")
    target_unit = target.scalar(select(DegerBirimi).where(DegerBirimi.kod == source_unit.kod))
    if target_unit is None or target_unit.uuid != source_unit.uuid:
        raise PilotAktarimHatasi("Hedef deger birimi katalogu uyusmuyor")
    return target_unit.id


def _relationship_map(
    source: Session,
    target: Session,
    source_row: KisiBorcIliskisi,
    result: PilotAktarimSonucu,
) -> int:
    target_row = target.scalar(
        select(KisiBorcIliskisi).where(KisiBorcIliskisi.uuid == source_row.uuid)
    )
    creditor_id = _person_map(source, target, source_row.alacakli_kisi_id, result)
    debtor_id = _person_map(source, target, source_row.borclu_kisi_id, result)
    unit_id = _unit_map(source, target, source_row.deger_birimi_id)
    creator_id = _creator_map(source, target, source_row.olusturan_kullanici_id)
    updater_id = _creator_map(source, target, source_row.guncelleyen_kullanici_id)
    comparable = (
        creditor_id,
        debtor_id,
        unit_id,
        source_row.sozlesme_turu,
        source_row.durum,
        source_row.baslangic_tarihi,
        source_row.planlanan_vade_tarihi,
        source_row.gercek_kapanis_tarihi,
        source_row.faiz_turu,
        source_row.faiz_orani,
    )
    if target_row is None:
        target_row = KisiBorcIliskisi(
            alacakli_kisi_id=creditor_id,
            borclu_kisi_id=debtor_id,
            deger_birimi_id=unit_id,
            sozlesme_turu=source_row.sozlesme_turu,
            durum=source_row.durum,
            baslangic_tarihi=source_row.baslangic_tarihi,
            planlanan_vade_tarihi=source_row.planlanan_vade_tarihi,
            gercek_kapanis_tarihi=source_row.gercek_kapanis_tarihi,
            faiz_turu=source_row.faiz_turu,
            faiz_orani=source_row.faiz_orani,
            aciklama=source_row.aciklama,
            uuid=source_row.uuid,
            olusturulma_zamani=source_row.olusturulma_zamani,
            olusturan_kullanici_id=creator_id,
            guncellenme_zamani=source_row.guncellenme_zamani,
            guncelleyen_kullanici_id=updater_id,
            versiyon_no=source_row.versiyon_no,
        )
        target.add(target_row)
        target.flush()
        _increment(result, "kisi_borc_iliskisi")
    elif (
        target_row.alacakli_kisi_id,
        target_row.borclu_kisi_id,
        target_row.deger_birimi_id,
        target_row.sozlesme_turu,
        target_row.durum,
        target_row.baslangic_tarihi,
        target_row.planlanan_vade_tarihi,
        target_row.gercek_kapanis_tarihi,
        target_row.faiz_turu,
        target_row.faiz_orani,
    ) != comparable:
        raise PilotAktarimHatasi("Ayni UUID icin borc iliskisi verisi farkli")
    return target_row.id


def _transfer_drawdowns(
    source: Session,
    target: Session,
    relationship_ids: dict[int, int],
    result: PilotAktarimSonucu,
) -> None:
    for row in source.scalars(select(KisiBorcKullandirimi).order_by(KisiBorcKullandirimi.id)):
        if row.islem_id is not None:
            raise PilotAktarimHatasi("Pilot kapsami canonical islem bagi iceremez")
        existing = target.scalar(
            select(KisiBorcKullandirimi).where(KisiBorcKullandirimi.uuid == row.uuid)
        )
        relationship_id = relationship_ids[row.kisi_borc_iliskisi_id]
        unit_id = _unit_map(source, target, row.deger_birimi_id)
        source_file_id = _source_file_map(source, target, row.kaynak_dosya_id)
        creator_id = _creator_map(source, target, row.olusturan_kullanici_id)
        if existing is None:
            target.add(
                KisiBorcKullandirimi(
                    kisi_borc_iliskisi_id=relationship_id,
                    islem_id=None,
                    kaynak_dosya_id=source_file_id,
                    kullandirim_turu=row.kullandirim_turu,
                    kullandirim_tarihi=row.kullandirim_tarihi,
                    miktar=row.miktar,
                    deger_birimi_id=unit_id,
                    tl_birim_kuru_fiyati=row.tl_birim_kuru_fiyati,
                    tl_karsiligi=row.tl_karsiligi,
                    kur_fiyat_zamani=row.kur_fiyat_zamani,
                    kur_fiyat_kaynagi=row.kur_fiyat_kaynagi,
                    aciklama=row.aciklama,
                    uuid=row.uuid,
                    olusturulma_zamani=row.olusturulma_zamani,
                    olusturan_kullanici_id=creator_id,
                )
            )
            _increment(result, "kisi_borc_kullandirimi")
        elif (
            existing.kisi_borc_iliskisi_id,
            existing.kaynak_dosya_id,
            existing.kullandirim_turu,
            existing.kullandirim_tarihi,
            existing.miktar,
            existing.deger_birimi_id,
            existing.tl_birim_kuru_fiyati,
            existing.tl_karsiligi,
            existing.kur_fiyat_kaynagi,
        ) != (
            relationship_id,
            source_file_id,
            row.kullandirim_turu,
            row.kullandirim_tarihi,
            row.miktar,
            unit_id,
            row.tl_birim_kuru_fiyati,
            row.tl_karsiligi,
            row.kur_fiyat_kaynagi,
        ):
            raise PilotAktarimHatasi("Ayni UUID icin kullandirim verisi farkli")


def _transfer_payments(
    source: Session,
    target: Session,
    relationship_ids: dict[int, int],
    result: PilotAktarimSonucu,
) -> None:
    for row in source.scalars(select(KisiBorcOdemeOlayi).order_by(KisiBorcOdemeOlayi.id)):
        if row.islem_id is not None:
            raise PilotAktarimHatasi("Pilot kapsami canonical islem bagi iceremez")
        existing = target.scalar(
            select(KisiBorcOdemeOlayi).where(KisiBorcOdemeOlayi.uuid == row.uuid)
        )
        relationship_id = relationship_ids[row.kisi_borc_iliskisi_id]
        payment_unit_id = _unit_map(source, target, row.odeme_deger_birimi_id)
        principal_unit_id = _unit_map(source, target, row.anapara_deger_birimi_id)
        source_file_id = _source_file_map(source, target, row.kaynak_dosya_id)
        creator_id = _creator_map(source, target, row.olusturan_kullanici_id)
        if existing is None:
            target.add(
                KisiBorcOdemeOlayi(
                    kisi_borc_iliskisi_id=relationship_id,
                    islem_id=None,
                    kaynak_dosya_id=source_file_id,
                    odeme_tarihi=row.odeme_tarihi,
                    odenen_miktar=row.odenen_miktar,
                    odeme_deger_birimi_id=payment_unit_id,
                    anapara_karsiligi_miktar=row.anapara_karsiligi_miktar,
                    anapara_deger_birimi_id=principal_unit_id,
                    tl_birim_kuru_fiyati=row.tl_birim_kuru_fiyati,
                    tl_karsiligi=row.tl_karsiligi,
                    kur_fiyat_zamani=row.kur_fiyat_zamani,
                    kur_fiyat_kaynagi=row.kur_fiyat_kaynagi,
                    odeme_turu=row.odeme_turu,
                    mutabakat_durumu=row.mutabakat_durumu,
                    aciklama=row.aciklama,
                    uuid=row.uuid,
                    olusturulma_zamani=row.olusturulma_zamani,
                    olusturan_kullanici_id=creator_id,
                )
            )
            _increment(result, "kisi_borc_odeme_olayi")
        elif (
            existing.kisi_borc_iliskisi_id,
            existing.kaynak_dosya_id,
            existing.odeme_tarihi,
            existing.odenen_miktar,
            existing.odeme_deger_birimi_id,
            existing.anapara_karsiligi_miktar,
            existing.anapara_deger_birimi_id,
            existing.tl_birim_kuru_fiyati,
            existing.tl_karsiligi,
            existing.odeme_turu,
            existing.mutabakat_durumu,
        ) != (
            relationship_id,
            source_file_id,
            row.odeme_tarihi,
            row.odenen_miktar,
            payment_unit_id,
            row.anapara_karsiligi_miktar,
            principal_unit_id,
            row.tl_birim_kuru_fiyati,
            row.tl_karsiligi,
            row.odeme_turu,
            row.mutabakat_durumu,
        ):
            raise PilotAktarimHatasi("Ayni UUID icin odeme verisi farkli")


def _transfer_valuations(
    source: Session,
    target: Session,
    relationship_ids: dict[int, int],
    result: PilotAktarimSonucu,
) -> None:
    for row in source.scalars(
        select(KisiBorcDegerlemeGoruntusu).order_by(KisiBorcDegerlemeGoruntusu.id)
    ):
        existing = target.scalar(
            select(KisiBorcDegerlemeGoruntusu).where(KisiBorcDegerlemeGoruntusu.uuid == row.uuid)
        )
        relationship_id = relationship_ids[row.kisi_borc_iliskisi_id]
        unit_id = _unit_map(source, target, row.deger_birimi_id)
        source_file_id = _source_file_map(source, target, row.kaynak_dosya_id)
        creator_id = _creator_map(source, target, row.olusturan_kullanici_id)
        if existing is None:
            target.add(
                KisiBorcDegerlemeGoruntusu(
                    kisi_borc_iliskisi_id=relationship_id,
                    kaynak_dosya_id=source_file_id,
                    degerleme_zamani=row.degerleme_zamani,
                    kalan_miktar=row.kalan_miktar,
                    deger_birimi_id=unit_id,
                    tl_birim_kuru_fiyati=row.tl_birim_kuru_fiyati,
                    tl_karsiligi=row.tl_karsiligi,
                    kur_fiyat_kaynagi=row.kur_fiyat_kaynagi,
                    uuid=row.uuid,
                    olusturulma_zamani=row.olusturulma_zamani,
                    olusturan_kullanici_id=creator_id,
                )
            )
            _increment(result, "kisi_borc_degerleme_goruntusu")
        elif (
            existing.kisi_borc_iliskisi_id,
            existing.kaynak_dosya_id,
            existing.degerleme_zamani,
            existing.kalan_miktar,
            existing.deger_birimi_id,
            existing.tl_birim_kuru_fiyati,
            existing.tl_karsiligi,
            existing.kur_fiyat_kaynagi,
        ) != (
            relationship_id,
            source_file_id,
            row.degerleme_zamani,
            row.kalan_miktar,
            unit_id,
            row.tl_birim_kuru_fiyati,
            row.tl_karsiligi,
            row.kur_fiyat_kaynagi,
        ):
            raise PilotAktarimHatasi("Ayni UUID icin degerleme verisi farkli")


def _relevant_person_uuids(session: Session) -> set[object]:
    person_ids = set(session.scalars(select(KisiBorcIliskisi.alacakli_kisi_id)).all())
    person_ids.update(session.scalars(select(KisiBorcIliskisi.borclu_kisi_id)).all())
    return set(session.scalars(select(Kisi.uuid).where(Kisi.id.in_(person_ids))).all())


def _verify(source: Session, target: Session, result: PilotAktarimSonucu) -> None:
    models = (
        KisiBorcIliskisi,
        KisiBorcKullandirimi,
        KisiBorcOdemeOlayi,
        KisiBorcDegerlemeGoruntusu,
    )
    for model in models:
        table = model.__tablename__
        result.kaynak_sayilari[table] = _count(source, model)
        result.hedef_sayilari[table] = _count(target, model)
        source_uuids = set(source.scalars(select(model.uuid)).all())
        target_uuids = set(target.scalars(select(model.uuid)).all())
        if source_uuids != target_uuids:
            raise PilotAktarimHatasi(f"UUID seti uyusmuyor: {table}")
        result.uuid_set_hashleri[table] = _uuid_hash(source_uuids)

    source_person_uuids = _relevant_person_uuids(source)
    target_person_uuids = set(
        target.scalars(select(Kisi.uuid).where(Kisi.uuid.in_(source_person_uuids))).all()
    )
    if source_person_uuids != target_person_uuids:
        raise PilotAktarimHatasi("Kisi UUID seti uyusmuyor")
    result.uuid_set_hashleri["kisi"] = _uuid_hash(source_person_uuids)
    result.kaynak_sayilari["kisi"] = len(source_person_uuids)
    result.hedef_sayilari["kisi"] = len(target_person_uuids)

    orphan_checks = (
        select(func.count())
        .select_from(KisiBorcIliskisi)
        .outerjoin(Kisi, Kisi.id == KisiBorcIliskisi.alacakli_kisi_id)
        .where(Kisi.id.is_(None)),
        select(func.count())
        .select_from(KisiBorcKullandirimi)
        .outerjoin(
            KisiBorcIliskisi,
            KisiBorcIliskisi.id == KisiBorcKullandirimi.kisi_borc_iliskisi_id,
        )
        .where(KisiBorcIliskisi.id.is_(None)),
        select(func.count())
        .select_from(KisiBorcOdemeOlayi)
        .outerjoin(
            KisiBorcIliskisi,
            KisiBorcIliskisi.id == KisiBorcOdemeOlayi.kisi_borc_iliskisi_id,
        )
        .where(KisiBorcIliskisi.id.is_(None)),
    )
    result.yetim_fk_sayisi = sum(int(target.scalar(query) or 0) for query in orphan_checks)
    if result.yetim_fk_sayisi:
        raise PilotAktarimHatasi("Yetim kisi borcu bagi bulundu")

    source_summary = sorted(kisi_borcu_ozetleri(source), key=lambda item: str(item["uuid"]))
    target_summary = sorted(kisi_borcu_ozetleri(target), key=lambda item: str(item["uuid"]))
    result.api_mutabakati = source_summary == target_summary
    if not result.api_mutabakati:
        raise PilotAktarimHatasi("Kisi borcu API mutabakati basarisiz")


def transfer_person_debts(
    source: Session,
    target: Session,
    *,
    verify: bool = True,
    fail_after: str | None = None,
) -> PilotAktarimSonucu:
    """Kisi borcu dilimini UUID koruyarak hedef oturuma idempotent aktarir."""

    result = PilotAktarimSonucu()
    relationship_ids: dict[int, int] = {}
    for row in source.scalars(select(KisiBorcIliskisi).order_by(KisiBorcIliskisi.id)):
        relationship_ids[row.id] = _relationship_map(source, target, row, result)
    if fail_after == "iliski":
        raise PilotAktarimHatasi("Test hata enjeksiyonu")
    _transfer_drawdowns(source, target, relationship_ids, result)
    _transfer_payments(source, target, relationship_ids, result)
    _transfer_valuations(source, target, relationship_ids, result)
    target.flush()
    if verify:
        _verify(source, target, result)
    return result


def verify_person_debts(source: Session, target: Session) -> PilotAktarimSonucu:
    result = PilotAktarimSonucu()
    _verify(source, target, result)
    return result
