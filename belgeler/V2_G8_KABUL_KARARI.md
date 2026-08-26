# G8 Kabul Kararı — Bilinen Veri Boşluğu

**Karar tarihi:** 2026-08-26
**Karar veren:** Kullanıcı (repository sahibi)
**Kapı:** G8 — API/UI shadow parity ve kullanıcı kabulü
**Sonuç:** **Bilinen boşlukla KABUL EDİLDİ.** G9 cutover'ın önü açıktır.

---

## 1. Kabul edilen boşluk

Legacy veritabanında görülen **389 hareketin** V2 kanıt zincirinde karşılığı
yoktur.

```text
hesap hareketi     70   (2026-01 .. 2026-07)
kart hareketi     319   (2026-01 .. 2026-08, Ocak-Mayis'ta yogun)
```

Bu sayı, dosya kümesi karşılaştırmasıyla değil **hareket düzeyinde ve
çokluk korunarak** ölçülmüştür (`scripts/v2_parity.py`). Dosya kümesi
karşılaştırması yanıltıcıdır: aynı belge yeniden indirildiğinde farklı
bayt ve farklı SHA-256 üretir.

## 2. Boşluğun nedeni

Kayıp hareketlerin kaynağı, kaynak kökünde bulunmayan üç belgedir:

```text
Subat 2026  Is Bankasi kredi karti ekstresi
Mart  2026  Is Bankasi kredi karti ekstresi
Nisan 2026  Is Bankasi kredi karti ekstresi
```

**Kullanıcı beyanı:** İş Bankası kredi kartı kapatılmıştır; o dönemlere
ait ekstreler bankadan yeniden temin edilemeyebilir.

Bu, bir veri kaybı riski değil **kapanmış bir hesabın geçmişidir**.
Legacy veritabanı silinmez (G11 ayrı ve açık onay gerektirir); o
hareketler inceleme için legacy'de durmaya devam eder.

## 3. Kabulden ÖNCE kapatılan boşluk

Bu karar, ölçülen boşluğun tamamını kapsamaz. Ölçüm ilk yapıldığında
kayıp **608 hareketti**; 219'u kabul değil **düzeltmeyle** kapandı:

- 173 hareketlik bir İş Bankası hesap özeti, 5 satırı bakiye zinciriyle
  çeliştiği için belge düzeyinde karantinaya atılıyordu. Satır
  düzeyindeki bir sorun için belge düzeyinde karantina yanlıştı;
  karantina kararı orana bağlandı ve **202 hareket geri geldi**.

Kabul edilen boşluk, düzeltilebilecek her şey düzeltildikten SONRA
kalandır.

## 4. Kabulün sınırı

Kabul **389 harekete kadar** geçerlidir ve bu sınır `v2_parity.py`
tarafından zorunlu kılınır:

```bash
uv run python scripts/v2_parity.py --kabul-edilen-hareket 389
```

Ölçülen kayıp bu sayıyı **aşarsa kapı yeniden kapanır**. Yeni bir kayıp,
eski bir kararla sessizce geçemez.

## 5. Kabulün kapsamadığı şeyler

```text
G11 (eski veritabaninin silinmesi) bu kararla ACILMAZ.
Ayri, acik ve ozel bir kullanici onayi gerektirir.
```

---

## İlgili belgeler

- [V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md](V2_GECIS_RESET_VE_GERI_DONUS_PLANI.md) — G8 tanımı
- [../AKTIF_GOREV.md](../AKTIF_GOREV.md) — güncel durum
