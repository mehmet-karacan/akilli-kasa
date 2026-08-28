"""Genel bakis ucu (API sozlesmesi 3.1).

**Bu ucun en onemli ozelligi, HESAPLAYAMADIGINI SOYLEMESIDIR.**

Bir ozet ekrani hesaplanamayan bir degeri sifir gostererek ya da eksik
veriden bir toplam uydurarak "calisiyor" gorunebilir; finans ekraninda
bu, sessizce yanlis bilgi vermektir. Bu yuzden her ozet alani `null`
olabilir ve `kapsam` blogu hangi degerin NEDEN hesaplanamadigini
soyler.

Ayrica donem gideri, mutabakati henuz ONAYLANMAMIS transfer adaylarini
icerir ve bu etki ayrica raporlanir: kart borcu odemesi bir gider degil
transferdir, ama iki ayagi birlestirilene kadar tek yonlu bir cikis
olarak durur (invariant I-C2).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql import Subquery

from akilli_kasa.v2.api.bagimliliklar import v2_oturumu
from akilli_kasa.v2.api.hatalar import ApiHatasi, HataKodu
from akilli_kasa.v2.api.tazelik import veri_tazeligi
from akilli_kasa.v2.api.tipler import Donem, Para, V2Sema, VeriTazeligi
from akilli_kasa.v2.hareket import Islem, IslemAyagi, IslemKaynagi, MutabakatAdayi
from akilli_kasa.v2.hesap_kaniti import HesapEkstresi
from akilli_kasa.v2.kart_kaniti import KartEkstresi
from akilli_kasa.v2.kurum_urun import BankaHesabi, FinansalUrun, KartHesabi

router = APIRouter(tags=["dashboard"])

GIZLI_DURUMLAR = ("IPTAL",)

#: Transfer olarak yeniden siniflandirilmayi bekleyen aday turu.
TRANSFER_ADAY_TURU = "KART_ODEMESI"


class DonemOzeti(V2Sema):
    """Donem gelir/gider ozeti.

    `transferler_dahil` alani bir uyari degil bir OLCUMDUR: onaylanmamis
    transfer adaylari gideri sisirir ve bunun buyuklugu bilinir.
    """

    donem_geliri: Para
    donem_gideri: Para
    islem_sayisi: int
    para_birimi: str
    transfer_adayi_sayisi: int
    transfer_adayi_tutari: Para


class VarlikOzeti(V2Sema):
    """Varlik ve borc ozeti. Hesaplanamayan deger `null` doner."""

    toplam_varlik: Para | None
    toplam_borc: Para | None
    net_varlik: Para | None
    para_birimi: str


class KapsamNotu(V2Sema):
    """Hesaplanamayan bir degerin gerekcesi."""

    alan: str
    neden: str


class DashboardCevabi(V2Sema):
    """Genel bakis cevabi."""

    donem: Donem
    varlik_ozeti: VarlikOzeti
    donem_ozeti: DonemOzeti
    kapsam: tuple[KapsamNotu, ...]
    veri_tazeligi: VeriTazeligi


def _yil_araligi(bugun: date) -> tuple[date, date]:
    return date(bugun.year, 1, 1), date(bugun.year, 12, 31)


@router.get("/dashboard", response_model=DashboardCevabi)
def dashboard(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    donem_baslangici: Annotated[date | None, Query()] = None,
    donem_bitisi: Annotated[date | None, Query()] = None,
) -> DashboardCevabi:
    """Genel bakis ozetini dondur.

    Varsayilan donem icinde bulunulan yildir; bu bir SUNUM TERCIHIDIR
    ve daha eski bir donem istenirse istek reddedilmez (karar K-08).
    """

    varsayilan_bas, varsayilan_bit = _yil_araligi(date.today())
    bas = donem_baslangici or varsayilan_bas
    bit = donem_bitisi or varsayilan_bit
    if bit < bas:
        raise ApiHatasi(
            HataKodu.GECERSIZ_TARIH_ARALIGI,
            "Bitis tarihi baslangictan once olamaz.",
            durum_kodu=400,
        )

    kapsam: list[KapsamNotu] = []
    varlik = _varliklari_hesapla(oturum, kapsam)
    donem = _donemi_hesapla(oturum, bas, bit)

    return DashboardCevabi(
        donem=Donem(baslangic=bas, bitis=bit),
        varlik_ozeti=varlik,
        donem_ozeti=donem,
        kapsam=tuple(kapsam),
        veri_tazeligi=veri_tazeligi(oturum),
    )


def _varliklari_hesapla(oturum: Session, kapsam: list[KapsamNotu]) -> VarlikOzeti:
    """Varlik ve borcu PROJELENMIS ekstrelerden hesapla.

    **Her urun icin yalnizca EN GUNCEL ekstre sayilir.** Ekstreler bir
    zaman serisidir, birikimli bir liste degil: ayni kartin bes aylik
    ekstresi toplanirsa borc bes kez sayilir. Ilk yazimda tam bu hata
    yapildi ve toplam borc 236.971,83 cikti; dogrusu 161.028,51.

    Bakiye bir hareket toplami da DEGILDIR: hareketlerden bakiye
    turetmek icin acilis bakiyesi gerekir ve o da yalniz bakiye zinciri
    kanitlanmis ekstrelerde vardir. Ekstresi olmayan hesabin bakiyesi
    BILINMEZ ve sifir SAYILMAZ.
    """

    ham_varlik, ekstreli_hesap = _guncel_hesap_bakiyesi(oturum)
    varlik: Decimal | None = ham_varlik if ekstreli_hesap else None
    toplam_hesap = oturum.scalar(select(func.count()).select_from(BankaHesabi)) or 0
    if ekstreli_hesap < toplam_hesap:
        kapsam.append(
            KapsamNotu(
                alan="toplam_varlik",
                neden=(
                    f"{toplam_hesap} banka hesabından {ekstreli_hesap} tanesinin "
                    "bakiye zinciri kanıtlanmış ekstresi var. Ekstresi olmayan "
                    "hesabın bakiyesi BİLİNMEZ ve sıfır sayılmaz."
                ),
            )
        )

    ham_borc, ekstreli_kart = _guncel_kart_borcu(oturum)
    borc: Decimal | None = ham_borc if ekstreli_kart else None
    toplam_kart = oturum.scalar(select(func.count()).select_from(KartHesabi)) or 0
    if ekstreli_kart == 0:
        kapsam.append(
            KapsamNotu(
                alan="toplam_borc",
                neden=(
                    f"{toplam_kart} kart hesabı var ama hiçbirinin ekstresi "
                    "projelenmedi; borç BİLİNMEZ ve sıfır sayılmaz."
                ),
            )
        )
    elif ekstreli_kart < toplam_kart:
        kapsam.append(
            KapsamNotu(
                alan="toplam_borc",
                neden=(
                    f"{toplam_kart} kart hesabından {ekstreli_kart} tanesinin "
                    "ekstresi projelendi. Ekstresi olmayan kartın borcu BİLİNMEZ."
                ),
            )
        )

    net = (varlik - borc) if (varlik is not None and borc is not None) else None
    if net is None:
        kapsam.append(
            KapsamNotu(
                alan="net_varlik",
                neden="Varlık ya da borç bilinmeden net varlık HESAPLANAMAZ.",
            )
        )
    return VarlikOzeti(
        toplam_varlik=varlik,
        toplam_borc=borc,
        net_varlik=net,
        para_birimi="TRY",
    )


def _guncel_hesap_bakiyesi(oturum: Session) -> tuple[Decimal, int]:
    """Her banka hesabinin EN GUNCEL ekstre kapanis bakiyesini topla."""

    alt = (
        select(HesapEkstresi.kapanis_bakiyesi.label("deger"))
        .distinct(HesapEkstresi.banka_hesabi_id)
        .order_by(HesapEkstresi.banka_hesabi_id, HesapEkstresi.donem_bitisi.desc())
        .subquery()
    )
    return _topla(oturum, alt)


def _guncel_kart_borcu(oturum: Session) -> tuple[Decimal, int]:
    """Her kart hesabinin EN GUNCEL ekstre donem borcunu topla."""

    alt = (
        select(KartEkstresi.donem_borcu.label("deger"))
        .distinct(KartEkstresi.kart_hesabi_id)
        .order_by(KartEkstresi.kart_hesabi_id, KartEkstresi.hesap_kesim_tarihi.desc())
        .subquery()
    )
    return _topla(oturum, alt)


def _topla(oturum: Session, alt: Subquery) -> tuple[Decimal, int]:
    """Alt sorgudaki degerleri topla ve satir sayisini dondur."""

    satirlar = oturum.execute(select(alt.c.deger)).all()
    toplam = sum(
        (Decimal(str(satir[0])) for satir in satirlar if satir[0] is not None),
        Decimal("0"),
    )
    return toplam, len(satirlar)


def _donemi_hesapla(oturum: Session, bas: date, bit: date) -> DonemOzeti:
    """Donem gelir ve giderini hesapla.

    Transferler K-05 geregi gelir/gidere GIRMEZ. Ama bir kart borcu
    odemesi, karsi ayagi baska belgede oldugu icin henuz TRANSFER
    etiketi tasimaz; tek yonlu bir cikis olarak durur ve gideri sisirir.
    Bu etkinin BUYUKLUGU olculur ve raporlanir; gizlenmez.
    """

    def toplam(yon: str) -> Decimal:
        deger = oturum.scalar(
            select(func.coalesce(func.sum(IslemAyagi.tutar), 0))
            .join(Islem, Islem.id == IslemAyagi.islem_id)
            .where(
                IslemAyagi.yon == yon,
                Islem.durum.not_in(GIZLI_DURUMLAR),
                Islem.olay_turu != "TRANSFER",
                Islem.olay_tarihi >= bas,
                Islem.olay_tarihi <= bit,
            )
        )
        return Decimal(str(deger or 0))

    aday_sayisi = (
        oturum.scalar(
            select(func.count())
            .select_from(MutabakatAdayi)
            .where(
                MutabakatAdayi.durum == "ACIK",
                MutabakatAdayi.aday_turu == TRANSFER_ADAY_TURU,
            )
        )
        or 0
    )
    aday_tutari = _aday_tutari(oturum, bas, bit)

    islem_sayisi = (
        oturum.scalar(
            select(func.count())
            .select_from(Islem)
            .where(
                Islem.durum.not_in(GIZLI_DURUMLAR),
                Islem.olay_turu != "TRANSFER",
                Islem.olay_tarihi >= bas,
                Islem.olay_tarihi <= bit,
            )
        )
        or 0
    )

    return DonemOzeti(
        donem_geliri=toplam("+"),
        donem_gideri=toplam("-"),
        islem_sayisi=islem_sayisi,
        para_birimi="TRY",
        transfer_adayi_sayisi=aday_sayisi,
        transfer_adayi_tutari=aday_tutari,
    )


class AyAkisi(V2Sema):
    """Bir ayin gelir/gider akisi."""

    ay: str
    gelir: Para
    gider: Para
    net: Para


class AylikAkis(V2Sema):
    """Aylik nakit akisi ve olcek bilgisi.

    `en_yuksek` cubuklarin olceklenmesi icindir. Olcek SUNUCUDAN gelir;
    arayuz kendi olcegini hesaplasaydi para degerlerini sayiya cevirmek
    zorunda kalirdi (kural A-04).
    """

    aylar: tuple[AyAkisi, ...]
    para_birimi: str
    en_yuksek: Para
    kapsam_notu: str


@router.get("/aylik-akis", response_model=AylikAkis)
def aylik_akis(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    baslangic: Annotated[date | None, Query()] = None,
    bitis: Annotated[date | None, Query()] = None,
) -> AylikAkis:
    """Aylik gelir/gider serisini dondur.

    Panonun donem ozetiyle AYNI kurali kullanir: transferler disarida
    (K-05), iptal islemler gizli. Iki ekran ayni donem icin farkli sayi
    gosterirse kullanici hangisine inanacagini bilemez.

    Tarih araliginin ALT SINIRI YOKTUR (kural A-07).
    """

    if baslangic and bitis and bitis < baslangic:
        raise ApiHatasi(
            HataKodu.GECERSIZ_TARIH_ARALIGI,
            "Bitis tarihi baslangictan once olamaz.",
            durum_kodu=400,
        )

    ay_sutunu = func.to_char(Islem.olay_tarihi, "YYYY-MM").label("ay")
    kosullar = [
        Islem.durum.not_in(GIZLI_DURUMLAR),
        Islem.olay_turu != "TRANSFER",
    ]
    if baslangic:
        kosullar.append(Islem.olay_tarihi >= baslangic)
    if bitis:
        kosullar.append(Islem.olay_tarihi <= bitis)

    sorgu = (
        select(
            ay_sutunu,
            IslemAyagi.yon,
            func.coalesce(func.sum(IslemAyagi.tutar), 0).label("tutar"),
        )
        .join(Islem, Islem.id == IslemAyagi.islem_id)
        .where(*kosullar)
        .group_by(ay_sutunu, IslemAyagi.yon)
        .order_by(ay_sutunu)
    )

    toplamlar: dict[str, dict[str, Decimal]] = {}
    for ay, yon, tutar in oturum.execute(sorgu):
        kutu = toplamlar.setdefault(ay, {"+": Decimal("0"), "-": Decimal("0")})
        kutu[yon] = Decimal(str(tutar or 0))

    aylar = tuple(
        AyAkisi(ay=ay, gelir=deger["+"], gider=deger["-"], net=deger["+"] - deger["-"])
        for ay, deger in sorted(toplamlar.items())
    )
    en_yuksek = max((max(ay.gelir, ay.gider) for ay in aylar), default=Decimal("0"))

    return AylikAkis(
        aylar=aylar,
        para_birimi="TRY",
        en_yuksek=en_yuksek,
        kapsam_notu=(
            "Transferler seriye GİRMEZ (kural K-05); mutabakatı onaylanmamış "
            "kart ödemeleri henüz transfer etiketi taşımadığı için gideri "
            "yüksek gösterebilir. Etkinin büyüklüğü panoda ölçülür."
        ),
    )


class UrunPayi(V2Sema):
    """Bir urunun donem icindeki cikis payi."""

    urun_uuid: str
    gorunen_ad: str
    urun_turu: str
    tutar: Para


class UrunDagilimi(V2Sema):
    """Cikislarin urun bazinda dagilimi.

    V1'in ayni yerinde KATEGORI dagilimi vardi. Kategori hicbir islemde
    dolu degil (olculdu: V2'de 0/1011, legacy'de 0/1335), bu yuzden
    dagilim var olan boyutla -- finansal urunle -- kuruluyor. Olmayan
    bir siniflandirmayi bos bir grafikle varmis gibi gostermek yerine,
    gercekten cevaplanabilen soru cevaplaniyor: para hangi hesaptan ve
    karttan cikti?
    """

    paylar: tuple[UrunPayi, ...]
    toplam: Para
    para_birimi: str


@router.get("/urun-dagilimi", response_model=UrunDagilimi)
def urun_dagilimi(
    oturum: Annotated[Session, Depends(v2_oturumu)],
    baslangic: Annotated[date | None, Query()] = None,
    bitis: Annotated[date | None, Query()] = None,
) -> UrunDagilimi:
    """Donem cikislarini urune gore topla, buyukten kucuge dondur."""

    if baslangic and bitis and bitis < baslangic:
        raise ApiHatasi(
            HataKodu.GECERSIZ_TARIH_ARALIGI,
            "Bitis tarihi baslangictan once olamaz.",
            durum_kodu=400,
        )

    kosullar = [
        IslemAyagi.yon == "-",
        Islem.durum.not_in(GIZLI_DURUMLAR),
        Islem.olay_turu != "TRANSFER",
    ]
    if baslangic:
        kosullar.append(Islem.olay_tarihi >= baslangic)
    if bitis:
        kosullar.append(Islem.olay_tarihi <= bitis)

    sorgu = (
        select(
            FinansalUrun.uuid,
            FinansalUrun.gorunen_ad,
            FinansalUrun.urun_turu,
            func.coalesce(func.sum(IslemAyagi.tutar), 0).label("tutar"),
        )
        .join(Islem, Islem.id == IslemAyagi.islem_id)
        .join(FinansalUrun, FinansalUrun.id == IslemAyagi.finansal_urun_id)
        .where(*kosullar)
        .group_by(FinansalUrun.uuid, FinansalUrun.gorunen_ad, FinansalUrun.urun_turu)
        .order_by(func.coalesce(func.sum(IslemAyagi.tutar), 0).desc())
    )

    paylar = tuple(
        UrunPayi(
            urun_uuid=str(uuid_degeri),
            gorunen_ad=gorunen_ad,
            urun_turu=urun_turu,
            tutar=Decimal(str(tutar or 0)),
        )
        for uuid_degeri, gorunen_ad, urun_turu, tutar in oturum.execute(sorgu)
    )
    toplam = sum((pay.tutar for pay in paylar), Decimal("0"))
    return UrunDagilimi(paylar=paylar, toplam=toplam, para_birimi="TRY")


def _aday_tutari(oturum: Session, bas: date, bit: date) -> Decimal:
    """Onaylanmamis transfer adaylarinin donem icindeki cikis tutari."""

    deger = oturum.scalar(
        select(func.coalesce(func.sum(IslemAyagi.tutar), 0))
        .join(Islem, Islem.id == IslemAyagi.islem_id)
        .join(IslemKaynagi, IslemKaynagi.islem_id == Islem.id)
        .join(
            MutabakatAdayi,
            MutabakatAdayi.sol_kaynak_kayit_id == IslemKaynagi.kaynak_kayit_id,
        )
        .where(
            MutabakatAdayi.durum == "ACIK",
            MutabakatAdayi.aday_turu == TRANSFER_ADAY_TURU,
            IslemAyagi.yon == "-",
            Islem.durum.not_in(GIZLI_DURUMLAR),
            Islem.olay_tarihi >= bas,
            Islem.olay_tarihi <= bit,
        )
    )
    return Decimal(str(deger or 0))
