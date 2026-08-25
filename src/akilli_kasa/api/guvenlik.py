from datetime import UTC, datetime
from functools import lru_cache

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from akilli_kasa.config import ayarlari_al
from akilli_kasa.db.session import db_oturumu
from akilli_kasa.guvenlik.access import AccessDogrulamaHatasi, AccessTokenDogrulayici
from akilli_kasa.guvenlik.yetkilendirme import (
    YetkilendirmeHatasi,
    kullanici_baglamini_bul,
    yerel_kullanici_baglamini_bul,
    yetkiyi_dogrula,
)

ENDPOINT_YETKI_MATRISI: dict[str, str] = {
    "kaynak_dosyalari": "BELGE_ISLE",
    "kaynak_dosyasi": "BELGE_ISLE",
    "kaynak_kayitlari": "BELGE_ISLE",
    "finansal_adaylar": "HAREKET_GORUNTULE",
    "finansal_aday_onayla": "HAREKET_ONAYLA",
    "finansal_adaylari_toplu_siniflandir": "HAREKET_SINIFLANDIR",
    "islemler": "HAREKET_GORUNTULE",
    "islem_ekle": "HAREKET_ONAYLA",
    "hesaplar": "FINANSAL_URUN_GORUNTULE",
    "hesap_ekle": "FINANSAL_URUN_YONET",
    "kategoriler": "HAREKET_GORUNTULE",
    "kategori_ekle": "HAREKET_SINIFLANDIR",
    "isyerleri": "HAREKET_GORUNTULE",
    "isyeri_ekle": "HAREKET_SINIFLANDIR",
    "adaylar": "HAREKET_GORUNTULE",
    "aday_reddet": "HAREKET_ONAYLA",
    "aday_onayla": "HAREKET_ONAYLA",
    "tara": "BELGE_ISLE",
    "gelenler": "BELGE_ISLE",
    "gelen_kaydet": "BELGE_YUKLE",
    "analiz_ozet": "RAPOR_GORUNTULE",
    "analiz_kategoriler": "RAPOR_GORUNTULE",
    "analiz_aylar": "RAPOR_GORUNTULE",
    "analiz_dashboard": "RAPOR_GORUNTULE",
    "analiz_hareketler": "HAREKET_GORUNTULE",
    "analiz_kisi_borclari": "RAPOR_GORUNTULE",
    "kisiler": "RAPOR_GORUNTULE",
    "kisi_borclari": "RAPOR_GORUNTULE",
    "kisi_borcu_kur_onerisi": "RAPOR_GORUNTULE",
    "kisi_borcu_detay": "RAPOR_GORUNTULE",
    "kisi_borcu_ekle": "FINANSAL_URUN_YONET",
    "kisi_borcu_kullandirim_ekle_route": "FINANSAL_URUN_YONET",
    "kisi_borcu_odeme_ekle_route": "FINANSAL_URUN_YONET",
    "kisi_borcu_degerleme_ekle_route": "FINANSAL_URUN_YONET",
    "kisi_borcu_durum_guncelle_route": "FINANSAL_URUN_YONET",
    "analiz_finansal_urunler": "FINANSAL_URUN_GORUNTULE",
    "analiz_bordrolar": "BORDRO_GORUNTULE",
    "analiz_banka_dosyalari": "BELGE_ISLE",
    "planlar": "RAPOR_GORUNTULE",
    "plan_ekle": "FINANSAL_URUN_YONET",
}


@lru_cache(maxsize=4)
def _dogrulayici_al(issuer: str, audience: str, jwks_url: str) -> AccessTokenDogrulayici:
    return AccessTokenDogrulayici(issuer=issuer, audience=audience, jwks_url=jwks_url)


def erisim_zorunlu(request: Request, db: Session = Depends(db_oturumu)) -> None:
    """Cloud profilinde Access + RBAC uygular; bilinmeyen endpoint'i reddeder."""

    ayarlar = ayarlari_al()
    if ayarlar.calisma_profili == "postgres_pilot":
        try:
            request.state.kullanici = yerel_kullanici_baglamini_bul(db, ayarlar.yerel_kullanici_adi)
        except YetkilendirmeHatasi as exc:
            raise HTTPException(503, str(exc)) from exc
        return
    if ayarlar.calisma_profili != "cloud":
        return

    endpoint = request.scope.get("endpoint")
    endpoint_adi = getattr(endpoint, "__name__", "")
    gerekli_yetki = ENDPOINT_YETKI_MATRISI.get(endpoint_adi)
    if gerekli_yetki is None:
        raise HTTPException(403, "Endpoint yetki matrisinde tanimli degil")

    token = request.headers.get(ayarlar.access_jwt_header) or request.cookies.get(
        "CF_Authorization"
    )
    if not token:
        raise HTTPException(401, "Access oturumu gerekli")
    try:
        dogrulayici = _dogrulayici_al(
            ayarlar.access_issuer or "",
            ayarlar.access_audience or "",
            ayarlar.access_jwks_url or "",
        )
        kimlik = dogrulayici.dogrula(token)
        baglam = kullanici_baglamini_bul(db, kimlik, simdi=datetime.now(UTC))
        yetkiyi_dogrula(baglam, gerekli_yetki)
    except AccessDogrulamaHatasi as exc:
        raise HTTPException(401, str(exc)) from exc
    except YetkilendirmeHatasi as exc:
        raise HTTPException(403, str(exc)) from exc
    request.state.kullanici = baglam
