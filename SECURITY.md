# Guvenlik Politikasi

## Desteklenen Surum

Aktif olarak yalniz `main` dalinin en son surumu desteklenir. Guvenlik duzeltmeleri
ayri bir dalda hazirlanip zorunlu kontrollerden sonra birlestirilir.

## Guvenlik Bildirimi

Guvenlik acigini herkese acik issue olarak yazmayin. GitHub repository icindeki
**Security > Report a vulnerability** akisiyla private security advisory acin.

Bildirimde tekrar uretme adimlari ve etkilenen surum bulunabilir; gercek finans belgesi,
OCR metni, hesap/kart numarasi, Access token'i, veritabani veya secret eklenmemelidir.

## Kapsam

- Dosya yukleme ve parser guvenligi
- Kimlik ve erisim siniri
- SQL/migration butunlugu
- Secret veya hassas veri sizintisi
- Dependency ve container aciklari

Guvenlik olayinda once ilgili erisim anahtari dondurulur, veri yazimi gerekiyorsa
durdurulur, sifreli yedek dogrulanir ve olay kaydi hassas payload olmadan tutulur.
