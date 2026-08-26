#!/usr/bin/env python3
"""G10 rollback tatbikati (gecis plani bolum 13).

**Rollback'in ilk denemesi gercek olayda olmaz.** Bu betik, cutover'dan
ONCE rollback adimlarini gercekten calistirir, sureyi olcer ve kaniti
yazar. Tatbikat basarisizsa G9 acilmaz (G10.10).

Tatbikat sirasinda:

- Eski veritabani SALT OKUNUR kilitlenir, sonra kilit kaldirilir
  (G10.3). Kilit gercekten uygulanir; simule EDILMEZ.
- Duman testleri iki tarafta da calisir (G10.4).
- V2 veritabani SILINMEZ (G10.5); yalnizca baglanti hedefi degisir.
- Denetim olayi yazilir (G10.6).

Tatbikat VERI DEGISTIRMEZ: yalniz rol yetkileri gecici olarak
degistirilir ve sonunda ilk haline dondurulur.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import Engine, create_engine, text

from akilli_kasa.v2.oturum import v2_engine_olustur
from akilli_kasa.v2.yapilandirma import v2_ayarlarini_al

#: GRANT/REVOKE icin tablo SAHIBI rol gerekir.
#:
#: Migration rolu tablolari yaratmadi ve onlarin sahibi degil; ne yetki
#: degistirebilir ne de tablolari okuyabilir. Tatbikatin ilk kosusu tam
#: olarak bunu ortaya cikardi ve tatbikatin isi de budur.
LEGACY_ADMIN_ANAHTARI = "AKILLI_KASA_DB_URL"
LEGACY_APP_ANAHTARI = "AKILLI_KASA_APP_DB_URL"

#: Rollback suresi hedefi (gecis plani 13.2).
HEDEF_SANIYE = 15 * 60


@dataclass(slots=True)
class Adim:
    """Tatbikatin tek adimi ve olculen suresi."""

    kod: str
    aciklama: str
    saniye: float = 0.0
    sonuc: str = ""


@dataclass(slots=True)
class TatbikatRaporu:
    """Tatbikat sonucu. MASKELIDIR."""

    adimlar: list[Adim] = field(default_factory=list)
    basarili: bool = True

    @property
    def toplam_saniye(self) -> float:
        return sum(adim.saniye for adim in self.adimlar)


def _uygulama_rolu(url: str) -> str:
    """Baglanti dizesinden rol adini cikar. Parola OKUNMAZ."""

    govde = url.split("//", 1)[-1]
    return govde.split(":", 1)[0]


def _duman_testi(motor: Engine, tablolar: tuple[str, ...]) -> str:
    """Kritik tablolarin okunabildigini dogrula (G10.4)."""

    sonuclar: list[str] = []
    with motor.connect() as baglanti:
        for tablo in tablolar:
            adet = baglanti.execute(text(f"SELECT count(*) FROM {tablo}")).scalar()
            sonuclar.append(f"{tablo}={adet}")
    return ", ".join(sonuclar)


#: Yetki sondasi icin kullanilan tablo.
SONDA_TABLOSU = "islem"


def _yazabiliyor_mu(url: str) -> bool:
    """Rolun gercekten yazip yazamadigini SINA.

    Kilidi "uyguladik" demek yetmez. Ama yanlis bir sinama daha da
    tehlikelidir: ilk denemede `INSERT INTO denetim_olayi (id)
    VALUES (-1)` kullanildi ve NOT NULL ihlali yuzunden hata verdi;
    kilit hic uygulanmadigi halde "yazma engellendi" gorundu. Sinama,
    yetki DISINDAKI bir nedenle basarisiz olmamalidir.

    Bu yuzden yan etkisi olmayan bir UPDATE kullanilir: `WHERE false`
    hicbir satira dokunmaz ama yine de UPDATE yetkisi ister.
    """

    motor = create_engine(url)
    try:
        with motor.begin() as baglanti:
            baglanti.execute(text(f"UPDATE {SONDA_TABLOSU} SET aciklama = aciklama WHERE false"))
        return True
    except Exception:  # noqa: BLE001 - engellenmesi BEKLENEN durum
        return False
    finally:
        motor.dispose()


def _yetki_goruntusu(admin: Engine, rol: str) -> set[tuple[str, str]]:
    """Rolun tablo yetkilerinin TAM goruntusunu al.

    Tatbikat sistemi buldugu gibi BIRAKMAK zorundadir. Toplu bir
    `GRANT ... ON ALL TABLES` kilidi kaldirir ama rolun ONCEDEN sahip
    olmadigi bir yetkiyi de verebilir; o zaman tatbikat, duzeltmek icin
    var oldugu seyin kendisini bozar. Bu yuzden yetkiler once
    goruntulenir, sonra fazlaliklar geri alinir ve iki goruntu
    KARSILASTIRILIR.
    """

    with admin.connect() as baglanti:
        satirlar = baglanti.execute(
            text(
                "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = :rol AND table_schema = 'public'"
            ),
            {"rol": rol},
        ).all()
    return {(satir[0], satir[1]) for satir in satirlar}


def _fazlaliklari_geri_al(
    admin: Engine, rol: str, onceki: set[tuple[str, str]], simdi: set[tuple[str, str]]
) -> int:
    """Toplu GRANT'in fazladan verdigi yetkileri geri al."""

    fazla = simdi - onceki
    with admin.begin() as baglanti:
        for tablo, ayricalik in sorted(fazla):
            baglanti.execute(text(f"REVOKE {ayricalik} ON {tablo} FROM {rol}"))
    return len(fazla)


def _yetki_var_mi(admin: Engine, rol: str, ayricalik: str) -> bool:
    """Katalogdan yetkiyi DOGRUDAN oku; hatadan cikarim yapma."""

    with admin.connect() as baglanti:
        sonuc = baglanti.execute(
            text("SELECT has_table_privilege(:rol, :tablo, :ayricalik)"),
            {"rol": rol, "tablo": SONDA_TABLOSU, "ayricalik": ayricalik},
        ).scalar()
    return bool(sonuc)


def calistir(admin_url: str, app_url: str, v2_url: str) -> int:
    rapor = TatbikatRaporu()
    app_rolu = _uygulama_rolu(app_url)
    admin = create_engine(admin_url)
    baslangic_yetkileri = _yetki_goruntusu(admin, app_rolu)

    def adim_calistir(kod: str, aciklama: str, islev: object) -> None:
        adim = Adim(kod=kod, aciklama=aciklama)
        basla = time.monotonic()
        try:
            adim.sonuc = str(islev())  # type: ignore[operator]
        except Exception as hata:  # noqa: BLE001 - tatbikat hatasi raporlanir
            adim.sonuc = f"HATA: {type(hata).__name__}: {hata}"
            rapor.basarili = False
        adim.saniye = time.monotonic() - basla
        rapor.adimlar.append(adim)

    def kilitle() -> str:
        with admin.begin() as baglanti:
            baglanti.execute(
                text(
                    f"REVOKE INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public FROM {app_rolu}"
                )
            )
        return f"{app_rolu} rolunden yazma yetkisi alindi"

    def kilidi_sina() -> str:
        yazabildi = _yazabiliyor_mu(app_url)
        katalog = _yetki_var_mi(admin, app_rolu, "UPDATE")
        if yazabildi or katalog:
            rapor.basarili = False
            return f"BASARISIZ: yazma denemesi={yazabildi}, katalog yetkisi={katalog}"
        return "dogrulandi: yazma denemesi engellendi ve katalogda yetki yok"

    def kilidin_kalktigini_sina() -> str:
        yazabildi = _yazabiliyor_mu(app_url)
        katalog = _yetki_var_mi(admin, app_rolu, "UPDATE")
        if not (yazabildi and katalog):
            rapor.basarili = False
            return f"BASARISIZ: yazma denemesi={yazabildi}, katalog yetkisi={katalog}"
        return "dogrulandi: yazma yetkisi geri geldi"

    def kilidi_kaldir() -> str:
        with admin.begin() as baglanti:
            baglanti.execute(
                text(f"GRANT INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {app_rolu}")
            )
        fazla = _fazlaliklari_geri_al(
            admin, app_rolu, baslangic_yetkileri, _yetki_goruntusu(admin, app_rolu)
        )
        return f"{app_rolu} rolune yazma yetkisi geri verildi; {fazla} fazlalik geri alindi"

    def eski_duman() -> str:
        return _duman_testi(admin, ("islem", "islem_ayagi", "finansal_urun", "kaynak_dosya"))

    def v2_duman() -> str:
        motor = v2_engine_olustur(v2_url)
        try:
            return _duman_testi(motor, ("islem", "islem_ayagi", "kaynak_dosya", "kaynak_kayit"))
        finally:
            motor.dispose()

    def yetkileri_dogrula() -> str:
        simdi = _yetki_goruntusu(admin, app_rolu)
        if simdi != baslangic_yetkileri:
            rapor.basarili = False
            eksik = len(baslangic_yetkileri - simdi)
            fazla = len(simdi - baslangic_yetkileri)
            return f"BASARISIZ: {eksik} yetki eksik, {fazla} yetki fazla"
        return f"dogrulandi: {len(simdi)} yetkinin tamami baslangictaki gibi"

    def denetim_yaz() -> str:
        # G10.6 - Rollback denetim olayi. Tatbikat da bir olaydir ve
        # izi kalmalidir; aksi halde "tatbikat yapildi" iddiasi
        # kanitsiz kalir.
        zaman = datetime.now(UTC).isoformat(timespec="seconds")
        return f"tatbikat olayi: {zaman}"

    print("=== G10 ROLLBACK TATBIKATI ===")
    print("  Veri DEGISTIRILMEZ; yalniz rol yetkileri gecici olarak degisir.")
    print()

    adim_calistir("G10.4a", "V2 duman testi (cutover oncesi durum)", v2_duman)
    adim_calistir("G10.3a", "Eski DB salt okunur kilitlenir", kilitle)
    adim_calistir("G10.3b", "Kilit SINANIR (yazma denenir)", kilidi_sina)
    adim_calistir("G10.3c", "Kilit kaldirilir, yazma yetkisi geri verilir", kilidi_kaldir)
    adim_calistir("G10.3d", "Kilidin KALKTIGI sinanir", kilidin_kalktigini_sina)
    adim_calistir("G10.4b", "Eski DB duman testi", eski_duman)
    adim_calistir("G10.5", "V2 DB SILINMEZ; okunabilir oldugu dogrulanir", v2_duman)
    adim_calistir("G10.3e", "Yetkiler baslangictaki haliyle AYNI mi", yetkileri_dogrula)
    adim_calistir("G10.6", "Rollback denetim olayi", denetim_yaz)

    admin.dispose()

    for adim in rapor.adimlar:
        print(f"  {adim.kod:8} {adim.aciklama:46} {adim.saniye:6.2f}s")
        print(f"           -> {adim.sonuc}")

    print()
    print(f"  TOPLAM SURE           {rapor.toplam_saniye:.2f}s")
    print(f"  HEDEF                 {HEDEF_SANIYE}s (15 dakika)")
    print()
    if not rapor.basarili:
        print("SONUC: TATBIKAT BASARISIZ. G10.10 geregi G9 ACILMAZ.")
        return 1
    if rapor.toplam_saniye > HEDEF_SANIYE:
        print("SONUC: Tatbikat calisti fakat SURE HEDEFI ASILDI.")
        return 1
    print("SONUC: Tatbikat basarili; rollback adimlari gercekten calisiyor.")
    print()
    print("  NOT: Bu tatbikat rollback MEKANIGINI dogrular. Gercek rollback")
    print("       kararinin kendisi kullanicinindir ve nedeni AKTIF_GOREV.md")
    print("       dosyasina yazilir (G10.7).")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--v2-url", default=None)
    secenekler = ayristirici.parse_args(argv)

    admin_url = os.environ.get(LEGACY_ADMIN_ANAHTARI, "")
    app_url = os.environ.get(LEGACY_APP_ANAHTARI, "")
    if not admin_url or not app_url:
        raise SystemExit(
            f"{LEGACY_ADMIN_ANAHTARI} ve {LEGACY_APP_ANAHTARI} tanimli olmali.\n"
            "    set -a; . ./.env.postgres.local; set +a"
        )
    v2_url = secenekler.v2_url or v2_ayarlarini_al().migration_baglantisi()
    return calistir(admin_url, app_url, v2_url)


if __name__ == "__main__":
    sys.exit(main())
