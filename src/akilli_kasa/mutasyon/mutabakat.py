"""Normalize PostgreSQL mutabakat adayi ve karar yazma kurallari."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import IslemKaynagi
from akilli_kasa.mutabakat_hedef.models import KayitMutabakatAdayi, MutabakatKarari


def _aday_json(aday: KayitMutabakatAdayi, karar: MutabakatKarari | None) -> dict:
    return {
        "id": aday.id,
        "sol_kaynak_kayit_id": aday.sol_kaynak_kayit_id,
        "sag_kaynak_kayit_id": aday.sag_kaynak_kayit_id,
        "tutar_skoru": aday.tutar_skoru,
        "tarih_skoru": aday.tarih_skoru,
        "metin_skoru": aday.metin_skoru,
        "baglam_skoru": aday.baglam_skoru,
        "toplam_skor": aday.toplam_skor,
        "aciklama": aday.gerekceler,
        "durum": karar.karar if karar else aday.durum,
        "karar_zamani": karar.karar_zamani if karar else None,
        "karar_notu": karar.karar_notu if karar else None,
    }


def mutabakat_adaylarini_listele(session: Session, *, limit: int = 200) -> list[dict]:
    rows = session.execute(
        select(KayitMutabakatAdayi, MutabakatKarari)
        .outerjoin(
            MutabakatKarari,
            MutabakatKarari.kayit_mutabakat_adayi_id == KayitMutabakatAdayi.id,
        )
        .order_by(KayitMutabakatAdayi.id.desc())
        .limit(limit)
    )
    return [_aday_json(aday, karar) for aday, karar in rows]


def _karar_ekle(
    session: Session,
    *,
    aday: KayitMutabakatAdayi,
    karar: str,
    kullanici_id: int,
    karar_notu: str | None = None,
) -> MutabakatKarari:
    if aday.durum != "ADAY":
        raise ValueError("Mutabakat adayi karar beklemiyor")
    if session.scalar(
        select(MutabakatKarari.id).where(MutabakatKarari.kayit_mutabakat_adayi_id == aday.id)
    ):
        raise ValueError("Mutabakat adayi daha once karara baglanmis")
    decision = MutabakatKarari(
        kayit_mutabakat_adayi_id=aday.id,
        karar=karar,
        karar_notu=karar_notu,
        karar_zamani=datetime.now().astimezone(),
        karar_kullanici_id=kullanici_id,
        olusturan_kullanici_id=kullanici_id,
    )
    session.add(decision)
    session.flush()
    return decision


def mutabakat_reddet(
    session: Session,
    *,
    aday_id: int,
    kullanici_id: int,
    karar_notu: str | None = None,
) -> dict:
    aday = session.get(KayitMutabakatAdayi, aday_id)
    if aday is None:
        raise LookupError("Mutabakat adayi bulunamadi")
    karar = _karar_ekle(
        session,
        aday=aday,
        karar="REDDEDILDI",
        kullanici_id=kullanici_id,
        karar_notu=karar_notu,
    )
    return _aday_json(aday, karar)


def mutabakat_onayla(session: Session, *, aday_id: int, kullanici_id: int) -> dict:
    aday = session.get(KayitMutabakatAdayi, aday_id)
    if aday is None:
        raise LookupError("Mutabakat adayi bulunamadi")
    source_ids = (aday.sol_kaynak_kayit_id, aday.sag_kaynak_kayit_id)
    links = list(
        session.scalars(select(IslemKaynagi).where(IslemKaynagi.kaynak_kayit_id.in_(source_ids)))
    )
    transaction_ids = {link.islem_id for link in links}
    if not transaction_ids:
        raise ValueError("Once kaynaklardan biri canonical isleme onaylanmalidir")
    if len(transaction_ids) != 1:
        raise ValueError("Kaynaklar farkli canonical islemlere bagli")
    transaction_id = next(iter(transaction_ids))
    linked_source_ids = {link.kaynak_kayit_id for link in links}
    for source_id in source_ids:
        if source_id in linked_source_ids:
            continue
        session.add(
            IslemKaynagi(
                islem_id=transaction_id,
                kaynak_kayit_id=source_id,
                bag_turu="KULLANICI_MUTABAKATI",
                guven_skoru=aday.toplam_skor,
                birincil_mi=False,
                algoritma_surumu="manuel-v1",
                karar_kullanici_id=kullanici_id,
                olusturan_kullanici_id=kullanici_id,
            )
        )
    karar = _karar_ekle(
        session,
        aday=aday,
        karar="ONAYLANDI",
        kullanici_id=kullanici_id,
    )
    return _aday_json(aday, karar)
