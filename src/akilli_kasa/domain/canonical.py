from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Islem, IslemKaynagi, KaynakKayit
from akilli_kasa.domain.services import IslemGirdisi
from akilli_kasa.kategorilendirme.service import islemi_kategorilendir


def kaynaktan_islem_olustur(
    session: Session,
    kaynak: KaynakKayit,
    tur: str,
    islem_zamani: datetime,
    tutar: Decimal | None = None,
    kaynak_hesap_id: int | None = None,
    hedef_hesap_id: int | None = None,
    kategori_id: int | None = None,
    isyeri_id: int | None = None,
    commit: bool = True,
) -> Islem:
    """Kullanici onayli kaynak kaydini bir kez canonical isleme cevir."""

    mevcut = session.scalar(select(IslemKaynagi).where(IslemKaynagi.kaynak_kayit_id == kaynak.id))
    if mevcut:
        raise ValueError("Kaynak kayit zaten canonical isleme bagli")
    secilen_tutar = tutar or kaynak.tutar
    if secilen_tutar is None:
        raise ValueError("Islem tutari secilmelidir")
    dogrulama = IslemGirdisi(
        tur=tur,
        tutar=secilen_tutar,
        kaynak_hesap_id=kaynak_hesap_id,
        hedef_hesap_id=hedef_hesap_id,
    )
    islem = Islem(
        tur=dogrulama.tur.value,
        islem_zamani=islem_zamani,
        tutar=dogrulama.tutar,
        para_birimi=kaynak.para_birimi,
        aciklama=kaynak.aciklama or "Belge kaydi",
        kaynak_hesap_id=kaynak_hesap_id,
        hedef_hesap_id=hedef_hesap_id,
        kategori_id=kategori_id,
        isyeri_id=isyeri_id,
    )
    session.add(islem)
    session.flush()
    if kategori_id is None:
        islemi_kategorilendir(session, islem)
    session.add(
        IslemKaynagi(
            islem_id=islem.id,
            kaynak_kayit_id=kaynak.id,
            bag_turu="KULLANICI_ONAYI",
            guven_skoru=Decimal("100"),
            birincil_mi=True,
        )
    )
    if commit:
        session.commit()
    return islem
