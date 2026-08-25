from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import extract, select
from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import (
    aylik_ozet,
    banka_dosyalari,
    bordro_ozeti,
    dashboard_ozeti,
    finans_ozeti,
    finansal_urun_katalogu,
    kategori_ozeti,
    son_hareketler,
)
from akilli_kasa.api.guvenlik import erisim_zorunlu
from akilli_kasa.config import ayarlari_al
from akilli_kasa.db.session import db_oturumu
from akilli_kasa.domain.canonical import kaynaktan_islem_olustur
from akilli_kasa.domain.models import (
    Hesap,
    Islem,
    IslemKaynagi,
    Isyeri,
    Kategori,
    KaynakDosya,
    KaynakKayit,
    MutabakatAdayi,
    PlanKalemi,
)
from akilli_kasa.finansal_urun.models import FinansalUrun
from akilli_kasa.gelenler.service import GelenBelgeHatasi, GelenKayitServisi
from akilli_kasa.ice_aktarma.service import IceAktarmaServisi
from akilli_kasa.kisi_borcu.kur_onerisi import tcmb_kur_al
from akilli_kasa.kisi_borcu.service import (
    kisi_borcu_detayi,
    kisi_borcu_ozetleri,
    kisi_borcu_tumu,
)
from akilli_kasa.mutabakat.service import MutabakatServisi
from akilli_kasa.mutasyon.hesap import hesap_olustur, hesaplari_listele
from akilli_kasa.mutasyon.islem import islem_olustur, islemleri_listele
from akilli_kasa.mutasyon.karsi_taraf import isyeri_olustur, isyerlerini_listele
from akilli_kasa.mutasyon.kategori import kategori_olustur, kategorileri_listele
from akilli_kasa.mutasyon.kisi_borcu import (
    kisi_borcu_degerleme_ekle,
    kisi_borcu_durumunu_guncelle,
    kisi_borcu_iliskisi_olustur,
    kisi_borcu_kullandirim_ekle,
    kisi_borcu_odeme_ekle,
    kisiler_listele,
)
from akilli_kasa.mutasyon.mutabakat import (
    mutabakat_adaylarini_listele,
    mutabakat_onayla,
    mutabakat_reddet,
)
from akilli_kasa.mutasyon.plan import plan_olustur
from akilli_kasa.planlama.service import plan_durumu

router = APIRouter(dependencies=[Depends(erisim_zorunlu)])


class HesapGirdi(BaseModel):
    ad: str
    tur: str
    para_birimi: str = Field(default="TRY", min_length=3, max_length=3)
    kurum_id: int | None = None
    hesap_turu: str = "DIGER"
    hesap_numarasi_sonu: str | None = Field(default=None, min_length=4, max_length=4)
    iban_sonu: str | None = Field(default=None, min_length=4, max_length=4)


class AdGirdi(BaseModel):
    ad: str
    tur: str = "GIDER"


class IslemGirdi(BaseModel):
    tur: str
    islem_zamani: datetime
    tutar: Decimal = Field(gt=0)
    para_birimi: str = "TRY"
    aciklama: str
    kaynak_hesap_id: int | None = None
    hedef_hesap_id: int | None = None


class PlanGirdi(BaseModel):
    ad: str
    donem: str = Field(pattern=r"^\d{4}-\d{2}$")
    hedef_tutar: Decimal = Field(gt=0)
    para_birimi: str = "TRY"
    kategori_id: int | None = None


class KaynakOnayGirdi(BaseModel):
    tur: str
    islem_zamani: datetime
    tutar: Decimal | None = Field(default=None, gt=0)
    kaynak_hesap_id: int | None = None
    hedef_hesap_id: int | None = None
    kategori_id: int | None = None
    isyeri_id: int | None = None


class TopluSiniflandirmaGirdi(BaseModel):
    hesap_id: int
    gelir_tutari: Decimal = Field(default=Decimal("200.00"), gt=0)
    para_birimi: str = "TRY"


class KisiBorcuOlusturGirdi(BaseModel):
    alacakli_kisi_id: int
    borclu_kisi_id: int
    deger_birimi: str = Field(min_length=3, max_length=20)
    baslangic_tarihi: date
    ilk_miktar: Decimal = Field(gt=0)
    aciklama: str
    faiz_turu: str = "FAIZSIZ"
    tl_birim_kuru_fiyati: Decimal | None = Field(default=None, gt=0)
    tl_karsiligi: Decimal | None = Field(default=None, ge=0)
    kur_fiyat_zamani: datetime | None = None
    kur_fiyat_kaynagi: str | None = None


class KisiBorcuKullandirimGirdi(BaseModel):
    tarih: date
    miktar: Decimal = Field(gt=0)
    aciklama: str | None = None
    tl_birim_kuru_fiyati: Decimal | None = Field(default=None, gt=0)
    tl_karsiligi: Decimal | None = Field(default=None, ge=0)
    kur_fiyat_zamani: datetime | None = None
    kur_fiyat_kaynagi: str | None = None


class KisiBorcuOdemeGirdi(BaseModel):
    tarih: date
    odenen_miktar: Decimal = Field(gt=0)
    odeme_deger_birimi: str = Field(min_length=3, max_length=20)
    anapara_karsiligi_miktar: Decimal = Field(gt=0)
    odeme_turu: str = "KISMI"
    aciklama: str | None = None
    tl_birim_kuru_fiyati: Decimal | None = Field(default=None, gt=0)
    tl_karsiligi: Decimal | None = Field(default=None, ge=0)
    kur_fiyat_zamani: datetime | None = None
    kur_fiyat_kaynagi: str | None = None


class KisiBorcuDegerlemeGirdi(BaseModel):
    tl_birim_kuru_fiyati: Decimal = Field(gt=0)
    kur_fiyat_kaynagi: str
    degerleme_zamani: datetime | None = None


class KisiBorcuDurumGirdi(BaseModel):
    durum: str
    gercek_kapanis_tarihi: date | None = None
    aciklama: str | None = None


def _sayfa(session: Session, model, limit: int, offset: int):
    return list(session.scalars(select(model).limit(limit).offset(offset)))


def _json(x, ham: bool = False) -> dict:
    d = {c.name: getattr(x, c.name) for c in x.__table__.columns}
    if not ham:
        d.pop("ham_metin", None)
        d.pop("ham_veri", None)
    return d


@router.get("/kaynak-dosyalari")
def kaynak_dosyalari(
    limit: int = Query(50, le=200), offset: int = 0, db: Session = Depends(db_oturumu)
):
    return [_json(x) for x in _sayfa(db, KaynakDosya, limit, offset)]


@router.get("/kaynak-dosyalari/{kimlik}")
def kaynak_dosyasi(kimlik: int, db: Session = Depends(db_oturumu)):
    x = db.get(KaynakDosya, kimlik)
    if not x:
        raise HTTPException(404, "Kaynak dosya bulunamadi")
    return _json(x)


@router.get("/kaynak-kayitlari")
def kaynak_kayitlari(
    ham: bool = False,
    limit: int = Query(50, le=200),
    offset: int = 0,
    db: Session = Depends(db_oturumu),
):
    return [_json(x, ham) for x in _sayfa(db, KaynakKayit, limit, offset)]


@router.get("/finansal-adaylar")
def finansal_adaylar(
    limit: int = Query(100, le=500), offset: int = 0, db: Session = Depends(db_oturumu)
):
    bagli = select(IslemKaynagi.kaynak_kayit_id)
    sorgu = (
        select(KaynakKayit)
        .where(KaynakKayit.tutar > 0, KaynakKayit.id.not_in(bagli))
        .limit(limit)
        .offset(offset)
    )
    return [
        {
            "id": x.id,
            "kaynak_dosya_id": x.kaynak_dosya_id,
            "islem_zamani": x.islem_zamani,
            "tutar": x.tutar,
            "para_birimi": x.para_birimi,
            "aciklama": x.aciklama,
            "kayit_turu": x.kayit_turu,
        }
        for x in db.scalars(sorgu)
    ]


@router.post("/finansal-adaylar/{kimlik}/onayla", status_code=201)
def finansal_aday_onayla(
    kimlik: int,
    g: KaynakOnayGirdi,
    request: Request,
    db: Session = Depends(db_oturumu),
):
    kaynak = db.get(KaynakKayit, kimlik)
    if not kaynak:
        raise HTTPException(404, "Kaynak kayit bulunamadi")
    try:
        if db.get_bind().dialect.name == "postgresql":
            baglam = getattr(request.state, "kullanici", None)
            if baglam is None:
                raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
            return islem_olustur(
                db,
                tur=g.tur,
                islem_zamani=g.islem_zamani,
                tutar=g.tutar or kaynak.tutar or Decimal("0"),
                para_birimi=kaynak.para_birimi,
                aciklama=kaynak.aciklama or "Belge kaydi",
                kaynak_finansal_urun_id=g.kaynak_hesap_id,
                hedef_finansal_urun_id=g.hedef_hesap_id,
                olusturan_kullanici_id=baglam.kullanici_id,
                kaynak_kayit_id=kaynak.id,
                kategori_tanimi_id=g.kategori_id,
                karsi_taraf_id=g.isyeri_id,
            )
        return _json(kaynaktan_islem_olustur(db, kaynak, **g.model_dump()))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/finansal-adaylar/toplu-siniflandir")
def finansal_adaylari_toplu_siniflandir(
    g: TopluSiniflandirmaGirdi,
    request: Request,
    db: Session = Depends(db_oturumu),
):
    if db.get_bind().dialect.name == "postgresql":
        if not db.get(FinansalUrun, g.hesap_id):
            raise HTTPException(404, "Finansal urun bulunamadi")
        baglam = getattr(request.state, "kullanici", None)
        if baglam is None:
            raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
        bagli = select(IslemKaynagi.kaynak_kayit_id)
        adaylar = list(
            db.scalars(
                select(KaynakKayit).where(
                    KaynakKayit.tutar > 0,
                    KaynakKayit.id.not_in(bagli),
                )
            )
        )
        sonuc = {"gelir": 0, "gider": 0, "atlanan": 0}
        for kaynak in adaylar:
            if kaynak.islem_zamani is None:
                sonuc["atlanan"] += 1
                continue
            gelir_mi = kaynak.tutar == g.gelir_tutari and kaynak.para_birimi == g.para_birimi
            tur = "GELIR" if gelir_mi else "GIDER"
            try:
                islem_olustur(
                    db,
                    tur=tur,
                    islem_zamani=kaynak.islem_zamani,
                    tutar=kaynak.tutar,
                    para_birimi=kaynak.para_birimi,
                    aciklama=kaynak.aciklama or "Belge kaydi",
                    kaynak_finansal_urun_id=None if gelir_mi else g.hesap_id,
                    hedef_finansal_urun_id=g.hesap_id if gelir_mi else None,
                    olusturan_kullanici_id=baglam.kullanici_id,
                    kaynak_kayit_id=kaynak.id,
                )
                sonuc[tur.casefold()] += 1
            except ValueError:
                sonuc["atlanan"] += 1
        return sonuc
    if not db.get(Hesap, g.hesap_id):
        raise HTTPException(404, "Hesap bulunamadi")
    bagli = select(IslemKaynagi.kaynak_kayit_id)
    adaylar = list(
        db.scalars(select(KaynakKayit).where(KaynakKayit.tutar > 0, KaynakKayit.id.not_in(bagli)))
    )
    sonuc = {"gelir": 0, "gider": 0, "atlanan": 0}
    for kaynak in adaylar:
        gelir_mi = kaynak.tutar == g.gelir_tutari and kaynak.para_birimi == g.para_birimi
        tur = "GELIR" if gelir_mi else "GIDER"
        hesaplar = {"hedef_hesap_id": g.hesap_id} if gelir_mi else {"kaynak_hesap_id": g.hesap_id}
        try:
            kaynaktan_islem_olustur(
                db,
                kaynak,
                tur,
                kaynak.islem_zamani or datetime.now().astimezone(),
                **hesaplar,
            )
            sonuc[tur.casefold()] += 1
        except ValueError:
            sonuc["atlanan"] += 1
    return sonuc


@router.get("/islemler")
def islemler(limit: int = Query(50, le=200), offset: int = 0, db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        return islemleri_listele(db, limit=limit, offset=offset)
    return [_json(x) for x in _sayfa(db, Islem, limit, offset)]


@router.post("/islemler", status_code=201)
def islem_ekle(g: IslemGirdi, request: Request, db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        baglam = getattr(request.state, "kullanici", None)
        if baglam is None:
            raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
        try:
            return islem_olustur(
                db,
                tur=g.tur,
                islem_zamani=g.islem_zamani,
                tutar=g.tutar,
                para_birimi=g.para_birimi,
                aciklama=g.aciklama,
                kaynak_finansal_urun_id=g.kaynak_hesap_id,
                hedef_finansal_urun_id=g.hedef_hesap_id,
                olusturan_kullanici_id=baglam.kullanici_id,
            )
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
    x = Islem(**g.model_dump())
    db.add(x)
    db.flush()
    return _json(x)


@router.get("/hesaplar")
def hesaplar(db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        return hesaplari_listele(db)
    return [_json(x) for x in _sayfa(db, Hesap, 200, 0)]


@router.post("/hesaplar", status_code=201)
def hesap_ekle(g: HesapGirdi, request: Request, db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        baglam = getattr(request.state, "kullanici", None)
        if baglam is None:
            raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
        try:
            return hesap_olustur(
                db,
                ad=g.ad,
                para_birimi=g.para_birimi,
                kurum_id=g.kurum_id,
                hesap_turu=g.hesap_turu,
                hesap_numarasi_sonu=g.hesap_numarasi_sonu,
                iban_sonu=g.iban_sonu,
                olusturan_kullanici_id=baglam.kullanici_id,
            )
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
    x = Hesap(**g.model_dump(include={"ad", "tur", "para_birimi"}))
    db.add(x)
    db.flush()
    return _json(x)


@router.get("/kategoriler")
def kategoriler(db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        return kategorileri_listele(db)
    return [_json(x) for x in _sayfa(db, Kategori, 200, 0)]


@router.post("/kategoriler", status_code=201)
def kategori_ekle(g: AdGirdi, request: Request, db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        baglam = getattr(request.state, "kullanici", None)
        if baglam is None:
            raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
        try:
            return kategori_olustur(
                db,
                ad=g.ad,
                tur=g.tur,
                olusturan_kullanici_id=baglam.kullanici_id,
            )
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
    x = Kategori(**g.model_dump())
    db.add(x)
    db.flush()
    return _json(x)


@router.get("/isyerleri")
def isyerleri(db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        return isyerlerini_listele(db)
    return [_json(x) for x in _sayfa(db, Isyeri, 200, 0)]


@router.post("/isyerleri", status_code=201)
def isyeri_ekle(g: AdGirdi, request: Request, db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        baglam = getattr(request.state, "kullanici", None)
        if baglam is None:
            raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
        try:
            return isyeri_olustur(
                db,
                ad=g.ad,
                olusturan_kullanici_id=baglam.kullanici_id,
            )
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
    from akilli_kasa.normalizasyon import metin_normalize

    x = Isyeri(ad=g.ad, normalize_ad=metin_normalize(g.ad))
    db.add(x)
    db.flush()
    return _json(x)


@router.get("/mutabakat-adaylari")
def adaylar(db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        return mutabakat_adaylarini_listele(db)
    return [_json(x) for x in _sayfa(db, MutabakatAdayi, 200, 0)]


@router.post("/mutabakat-adaylari/{kimlik}/reddet")
def aday_reddet(kimlik: int, request: Request, db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        baglam = getattr(request.state, "kullanici", None)
        if baglam is None:
            raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
        try:
            return mutabakat_reddet(
                db,
                aday_id=kimlik,
                kullanici_id=baglam.kullanici_id,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
    x = db.get(MutabakatAdayi, kimlik)
    if not x:
        raise HTTPException(404, "Aday bulunamadi")
    MutabakatServisi(db).reddet(x)
    return {"durum": "REDDEDILDI"}


@router.post("/mutabakat-adaylari/{kimlik}/onayla")
def aday_onayla(kimlik: int, request: Request, db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        baglam = getattr(request.state, "kullanici", None)
        if baglam is None:
            raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
        try:
            return mutabakat_onayla(
                db,
                aday_id=kimlik,
                kullanici_id=baglam.kullanici_id,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
    x = db.get(MutabakatAdayi, kimlik)
    if not x:
        raise HTTPException(404, "Aday bulunamadi")
    return _json(MutabakatServisi(db).onayla(x))


@router.post("/ice-aktarma/tara")
def tara(request: Request, db: Session = Depends(db_oturumu)):
    baglam = getattr(request.state, "kullanici", None)
    return IceAktarmaServisi(
        db,
        olusturan_kullanici_id=baglam.kullanici_id if baglam else None,
    ).dizin_tara(ayarlari_al().gelenler_dizini)


@router.get("/gelenler")
def gelenler(
    yil: int = Query(2026, ge=2026),
    ay: int | None = Query(default=None, ge=1, le=12),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(db_oturumu),
):
    sorgu = (
        select(KaynakDosya)
        .where(extract("year", KaynakDosya.olusturulma_zamani) == yil)
        .order_by(KaynakDosya.olusturulma_zamani.desc())
        .limit(limit)
    )
    if ay:
        sorgu = sorgu.where(extract("month", KaynakDosya.olusturulma_zamani) == ay)
    kaynaklar = list(db.scalars(sorgu))
    aday_ozetleri: dict[int, dict[str, int]] = {
        kaynak.id: {"aday_sayisi": 0, "eksik_tarih_sayisi": 0} for kaynak in kaynaklar
    }
    if aday_ozetleri:
        kayitlar = db.execute(
            select(
                KaynakKayit.kaynak_dosya_id,
                KaynakKayit.tutar,
                KaynakKayit.islem_zamani,
            ).where(KaynakKayit.kaynak_dosya_id.in_(aday_ozetleri))
        )
        for kaynak_id, tutar, islem_zamani in kayitlar:
            if tutar is None or tutar <= 0:
                continue
            aday_ozetleri[kaynak_id]["aday_sayisi"] += 1
            if islem_zamani is None:
                aday_ozetleri[kaynak_id]["eksik_tarih_sayisi"] += 1
    return [
        {
            "id": kaynak.id,
            "ad": kaynak.orijinal_ad,
            "kaynak_turu": kaynak.kaynak_turu,
            "boyut_bayt": kaynak.boyut_bayt,
            "durum": kaynak.durum,
            "olusturulma_zamani": kaynak.olusturulma_zamani,
            "islenme_zamani": kaynak.islenme_zamani,
            **aday_ozetleri[kaynak.id],
            "uyari_kodu": kaynak.hata_ozeti if kaynak.durum == "KARANTINA" else None,
        }
        for kaynak in kaynaklar
    ]


@router.post("/gelenler", status_code=201)
async def gelen_kaydet(
    request: Request,
    belge: UploadFile | None = File(default=None),
    aciklama: str | None = Form(default=None, max_length=4000),
    db: Session = Depends(db_oturumu),
):
    ayarlar = ayarlari_al()
    servis = GelenKayitServisi(
        db,
        dizin=ayarlar.gelenler_dizini,
        boyut_siniri=ayarlar.gelen_belge_ust_siniri,
    )
    try:
        yol, yeni = servis.kaydet(
            dosya_adi=belge.filename if belge else None,
            akis=belge.file if belge else None,
            aciklama=aciklama,
        )
        if not yeni:
            return {"durum": "TEKRAR", "islendi": False}
        try:
            baglam = getattr(request.state, "kullanici", None)
            kaynak, islendi = IceAktarmaServisi(
                db,
                olusturan_kullanici_id=baglam.kullanici_id if baglam else None,
            ).ice_aktar(yol)
        except (ValueError, OSError):
            return {"durum": "KAYDEDILDI", "islendi": False}
        return {"durum": kaynak.durum, "islendi": islendi, "kaynak_id": kaynak.id}
    except GelenBelgeHatasi as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        if belge:
            await belge.close()


@router.get("/analiz/ozet")
def analiz_ozet(yil: int = Query(2026, ge=2026), db: Session = Depends(db_oturumu)):
    return finans_ozeti(db, yil)


@router.get("/analiz/kategoriler")
def analiz_kategoriler(yil: int = Query(2026, ge=2026), db: Session = Depends(db_oturumu)):
    return kategori_ozeti(db, yil=yil)


@router.get("/analiz/aylar")
def analiz_aylar(yil: int = Query(2026, ge=2026), db: Session = Depends(db_oturumu)):
    return aylik_ozet(db, yil)


@router.get("/analiz/dashboard")
def analiz_dashboard(
    yil: int = Query(2026, ge=2026),
    ay: int | None = Query(default=None, ge=1, le=12),
    son_islem_limiti: int = Query(50, ge=5, le=200),
    db: Session = Depends(db_oturumu),
):
    return dashboard_ozeti(db, son_islem_limiti=son_islem_limiti, yil=yil, ay=ay)


@router.get("/analiz/hareketler")
def analiz_hareketler(
    yil: int = Query(2026, ge=2026),
    ay: int | None = Query(default=None, ge=1, le=12),
    tur: str | None = Query(default=None, pattern=r"^(GELIR|GIDER|IADE|TRANSFER)$"),
    kategori: str | None = Query(default=None, min_length=1, max_length=120),
    limit: int = Query(500, ge=1, le=2000),
    db: Session = Depends(db_oturumu),
):
    return son_hareketler(db, limit=limit, yil=yil, ay=ay, tur=tur, kategori=kategori)


@router.get("/analiz/kisi-borclari")
def analiz_kisi_borclari(db: Session = Depends(db_oturumu)):
    return kisi_borcu_ozetleri(db)


@router.get("/kisiler")
def kisiler(db: Session = Depends(db_oturumu)):
    return kisiler_listele(db)


@router.get("/kisi-borclari")
def kisi_borclari(db: Session = Depends(db_oturumu)):
    return kisi_borcu_tumu(db)


@router.get("/kisi-borclari/kur-onerisi")
def kisi_borcu_kur_onerisi(birim: str = Query(min_length=3, max_length=3)):
    return {"oneri": tcmb_kur_al(birim)}


@router.get("/kisi-borclari/{kimlik}")
def kisi_borcu_detay(kimlik: str, db: Session = Depends(db_oturumu)):
    try:
        return kisi_borcu_detayi(db, kimlik)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/kisi-borclari", status_code=201)
def kisi_borcu_ekle(g: KisiBorcuOlusturGirdi, request: Request, db: Session = Depends(db_oturumu)):
    baglam = getattr(request.state, "kullanici", None)
    if baglam is None:
        raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
    try:
        return kisi_borcu_iliskisi_olustur(
            db,
            alacakli_kisi_id=g.alacakli_kisi_id,
            borclu_kisi_id=g.borclu_kisi_id,
            deger_birimi_kod=g.deger_birimi,
            baslangic_tarihi=g.baslangic_tarihi,
            ilk_miktar=g.ilk_miktar,
            aciklama=g.aciklama,
            faiz_turu=g.faiz_turu,
            tl_birim_kuru_fiyati=g.tl_birim_kuru_fiyati,
            tl_karsiligi=g.tl_karsiligi,
            kur_fiyat_zamani=g.kur_fiyat_zamani,
            kur_fiyat_kaynagi=g.kur_fiyat_kaynagi,
            olusturan_kullanici_id=baglam.kullanici_id,
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/kisi-borclari/{kimlik}/kullandirimlar", status_code=201)
def kisi_borcu_kullandirim_ekle_route(
    kimlik: str, g: KisiBorcuKullandirimGirdi, request: Request, db: Session = Depends(db_oturumu)
):
    baglam = getattr(request.state, "kullanici", None)
    if baglam is None:
        raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
    try:
        return kisi_borcu_kullandirim_ekle(
            db,
            iliski_uuid=kimlik,
            tarih=g.tarih,
            miktar=g.miktar,
            aciklama=g.aciklama,
            tl_birim_kuru_fiyati=g.tl_birim_kuru_fiyati,
            tl_karsiligi=g.tl_karsiligi,
            kur_fiyat_zamani=g.kur_fiyat_zamani,
            kur_fiyat_kaynagi=g.kur_fiyat_kaynagi,
            olusturan_kullanici_id=baglam.kullanici_id,
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/kisi-borclari/{kimlik}/odemeler", status_code=201)
def kisi_borcu_odeme_ekle_route(
    kimlik: str, g: KisiBorcuOdemeGirdi, request: Request, db: Session = Depends(db_oturumu)
):
    baglam = getattr(request.state, "kullanici", None)
    if baglam is None:
        raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
    try:
        return kisi_borcu_odeme_ekle(
            db,
            iliski_uuid=kimlik,
            tarih=g.tarih,
            odenen_miktar=g.odenen_miktar,
            odeme_deger_birimi_kod=g.odeme_deger_birimi,
            anapara_karsiligi_miktar=g.anapara_karsiligi_miktar,
            odeme_turu=g.odeme_turu,
            aciklama=g.aciklama,
            tl_birim_kuru_fiyati=g.tl_birim_kuru_fiyati,
            tl_karsiligi=g.tl_karsiligi,
            kur_fiyat_zamani=g.kur_fiyat_zamani,
            kur_fiyat_kaynagi=g.kur_fiyat_kaynagi,
            olusturan_kullanici_id=baglam.kullanici_id,
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/kisi-borclari/{kimlik}/degerleme", status_code=201)
def kisi_borcu_degerleme_ekle_route(
    kimlik: str, g: KisiBorcuDegerlemeGirdi, request: Request, db: Session = Depends(db_oturumu)
):
    baglam = getattr(request.state, "kullanici", None)
    if baglam is None:
        raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
    try:
        return kisi_borcu_degerleme_ekle(
            db,
            iliski_uuid=kimlik,
            tl_birim_kuru_fiyati=g.tl_birim_kuru_fiyati,
            kur_fiyat_kaynagi=g.kur_fiyat_kaynagi,
            degerleme_zamani=g.degerleme_zamani,
            olusturan_kullanici_id=baglam.kullanici_id,
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.patch("/kisi-borclari/{kimlik}")
def kisi_borcu_durum_guncelle_route(
    kimlik: str, g: KisiBorcuDurumGirdi, request: Request, db: Session = Depends(db_oturumu)
):
    baglam = getattr(request.state, "kullanici", None)
    if baglam is None:
        raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
    try:
        return kisi_borcu_durumunu_guncelle(
            db,
            iliski_uuid=kimlik,
            durum=g.durum,
            gercek_kapanis_tarihi=g.gercek_kapanis_tarihi,
            aciklama=g.aciklama,
            olusturan_kullanici_id=baglam.kullanici_id,
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/analiz/finansal-urunler")
def analiz_finansal_urunler(db: Session = Depends(db_oturumu)):
    return finansal_urun_katalogu(db)


@router.get("/analiz/bordrolar")
def analiz_bordrolar(
    yil: int = Query(2026, ge=2026),
    ay: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(db_oturumu),
):
    return bordro_ozeti(db, yil, ay)


@router.get("/analiz/banka-dosyalari")
def analiz_banka_dosyalari(
    yil: int = Query(2026, ge=2026),
    ay: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(db_oturumu),
):
    return banka_dosyalari(db, yil, ay)


@router.get("/planlar")
def planlar(donem: str, db: Session = Depends(db_oturumu)):
    return plan_durumu(db, donem)


@router.post("/planlar", status_code=201)
def plan_ekle(g: PlanGirdi, request: Request, db: Session = Depends(db_oturumu)):
    if db.get_bind().dialect.name == "postgresql":
        baglam = getattr(request.state, "kullanici", None)
        if baglam is None:
            raise HTTPException(503, "PostgreSQL yazma aktoru bulunamadi")
        try:
            return _json(
                plan_olustur(
                    db,
                    ad=g.ad,
                    donem=g.donem,
                    hedef_tutar=g.hedef_tutar,
                    para_birimi=g.para_birimi,
                    kategori_tanimi_id=g.kategori_id,
                    olusturan_kullanici_id=baglam.kullanici_id,
                )
            )
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
    x = PlanKalemi(**g.model_dump())
    db.add(x)
    db.flush()
    return _json(x)
