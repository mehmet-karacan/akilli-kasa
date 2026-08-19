"""Normalize canonical hareket ve ayak yazma kurallari."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Islem, IslemKaynagi, KaynakKayit
from akilli_kasa.finansal_urun.models import FinansalUrun
from akilli_kasa.hareket_hedef.models import IslemAyagi
from akilli_kasa.mutabakat_hedef.models import (
    IslemKarsiTarafi,
    IslemKategoriAtamasi,
    KarsiTaraf,
    KategoriTanimi,
)

ISLEM_TURLERI = frozenset({"GELIR", "GIDER", "IADE", "TRANSFER"})


def _urun(session: Session, product_id: int | None) -> FinansalUrun | None:
    if product_id is None:
        return None
    product = session.get(FinansalUrun, product_id)
    if product is None or product.durum != "AKTIF":
        raise ValueError("Etkin finansal urun bulunamadi")
    return product


def _ayak_turu_ve_yonu(
    tur: str, product: FinansalUrun | None, *, kaynak_mi: bool
) -> tuple[str, str]:
    if product is None:
        if tur == "GIDER":
            return "GIDER_ETKISI", "ARTIS"
        if tur == "GELIR":
            return "GELIR_ETKISI", "ARTIS"
        if tur == "IADE":
            return "GIDER_ETKISI", "AZALIS"
        return "HARICI", "AZALIS" if kaynak_mi else "ARTIS"
    if product.urun_turu in {"KART_HESABI", "KREDI"}:
        return "BORC", "ARTIS" if kaynak_mi else "AZALIS"
    return "VARLIK", "AZALIS" if kaynak_mi else "ARTIS"


def _islem_json(row: Islem, source_id: int | None, target_id: int | None) -> dict:
    return {
        "id": row.id,
        "uuid": row.uuid,
        "tur": row.tur,
        "durum": row.durum,
        "islem_zamani": row.islem_zamani,
        "tutar": row.tutar,
        "para_birimi": row.para_birimi,
        "aciklama": row.aciklama,
        "kaynak_hesap_id": source_id,
        "hedef_hesap_id": target_id,
        "raporlama_disi": row.raporlama_disi,
    }


def islemleri_listele(session: Session, *, limit: int, offset: int) -> list[dict]:
    transactions = list(
        session.scalars(
            select(Islem)
            .order_by(Islem.islem_zamani.desc(), Islem.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    if not transactions:
        return []
    legs = session.scalars(
        select(IslemAyagi)
        .where(IslemAyagi.islem_id.in_([row.id for row in transactions]))
        .order_by(IslemAyagi.islem_id, IslemAyagi.sira_no)
    )
    product_ids: dict[int, list[int | None]] = {row.id: [None, None] for row in transactions}
    for leg in legs:
        if leg.sira_no in {1, 2}:
            product_ids[leg.islem_id][leg.sira_no - 1] = leg.finansal_urun_id
    return [_islem_json(row, *product_ids[row.id]) for row in transactions]


def islem_olustur(
    session: Session,
    *,
    tur: str,
    islem_zamani: datetime,
    tutar: Decimal,
    para_birimi: str,
    aciklama: str,
    kaynak_finansal_urun_id: int | None,
    hedef_finansal_urun_id: int | None,
    olusturan_kullanici_id: int,
    kaynak_kayit_id: int | None = None,
    kategori_tanimi_id: int | None = None,
    karsi_taraf_id: int | None = None,
) -> dict:
    tur = tur.strip().upper()
    if tur not in ISLEM_TURLERI:
        raise ValueError("Islem turu gecersiz")
    if tutar <= 0:
        raise ValueError("Islem tutari pozitif olmalidir")
    para_birimi = para_birimi.strip().upper()
    if len(para_birimi) != 3 or not para_birimi.isalpha():
        raise ValueError("Para birimi uc harfli kod olmalidir")
    aciklama = aciklama.strip()
    if not aciklama:
        raise ValueError("Islem aciklamasi bos olamaz")
    source = _urun(session, kaynak_finansal_urun_id)
    target = _urun(session, hedef_finansal_urun_id)
    if tur == "GIDER" and source is None:
        raise ValueError("Gider icin kaynak finansal urun zorunludur")
    if tur in {"GELIR", "IADE"} and target is None:
        raise ValueError("Gelir veya iade icin hedef finansal urun zorunludur")
    if tur == "TRANSFER" and (source is None or target is None or source.id == target.id):
        raise ValueError("Transfer icin farkli kaynak ve hedef finansal urun zorunludur")
    source_record = session.get(KaynakKayit, kaynak_kayit_id) if kaynak_kayit_id else None
    if kaynak_kayit_id is not None and source_record is None:
        raise ValueError("Kaynak kayit bulunamadi")
    if source_record is not None and session.scalar(
        select(IslemKaynagi.id).where(IslemKaynagi.kaynak_kayit_id == source_record.id)
    ):
        raise ValueError("Kaynak kayit zaten canonical isleme bagli")
    category = session.get(KategoriTanimi, kategori_tanimi_id) if kategori_tanimi_id else None
    if kategori_tanimi_id is not None and (category is None or not category.aktif_mi):
        raise ValueError("Etkin kategori bulunamadi")
    if category is not None and category.tur not in {tur, "RAPOR_DISI"}:
        if not (tur == "IADE" and category.tur == "GIDER"):
            raise ValueError("Kategori ile islem turu uyumsuz")
    counterparty = session.get(KarsiTaraf, karsi_taraf_id) if karsi_taraf_id else None
    if karsi_taraf_id is not None and (counterparty is None or not counterparty.aktif_mi):
        raise ValueError("Etkin karsi taraf bulunamadi")

    row = Islem(
        tur=tur,
        durum="ONAYLANDI",
        islem_zamani=islem_zamani,
        tutar=tutar,
        para_birimi=para_birimi,
        aciklama=aciklama,
        kaynak_hesap_id=None,
        hedef_hesap_id=None,
        raporlama_disi=False,
        olusturan_kullanici_id=olusturan_kullanici_id,
        versiyon_no=1,
    )
    session.add(row)
    session.flush()
    for sequence, (product, source_side) in enumerate(((source, True), (target, False)), start=1):
        leg_type, direction = _ayak_turu_ve_yonu(tur, product, kaynak_mi=source_side)
        session.add(
            IslemAyagi(
                islem_id=row.id,
                finansal_urun_id=product.id if product else None,
                kisi_borc_iliskisi_id=None,
                sira_no=sequence,
                ayak_turu=leg_type,
                yon=direction,
                tutar=tutar,
                para_birimi=para_birimi,
                olusturan_kullanici_id=olusturan_kullanici_id,
            )
        )
    if source_record is not None:
        session.add(
            IslemKaynagi(
                islem_id=row.id,
                kaynak_kayit_id=source_record.id,
                bag_turu="KULLANICI_ONAYI",
                eslesen_tutar=tutar,
                guven_skoru=Decimal("100"),
                birincil_mi=True,
                algoritma_surumu="manuel-v1",
                karar_kullanici_id=olusturan_kullanici_id,
                olusturan_kullanici_id=olusturan_kullanici_id,
            )
        )
    if category is not None:
        session.add(
            IslemKategoriAtamasi(
                islem_id=row.id,
                kategori_tanimi_id=category.id,
                kaynak_kayit_id=source_record.id if source_record else None,
                atama_turu="KULLANICI",
                guven_skoru=Decimal("100"),
                gerekce="Kullanici onayi",
                durum="GECERLI",
                olusturan_kullanici_id=olusturan_kullanici_id,
            )
        )
    if counterparty is not None:
        session.add(
            IslemKarsiTarafi(
                islem_id=row.id,
                karsi_taraf_id=counterparty.id,
                kaynak_kayit_id=source_record.id if source_record else None,
                rol="ISYERI",
                olusturan_kullanici_id=olusturan_kullanici_id,
            )
        )
    session.flush()
    return _islem_json(row, source.id if source else None, target.id if target else None)
