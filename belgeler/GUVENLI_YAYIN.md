# Guvenli Yayin Kontrol Listesi

- Python 3.12 CI testleri, Ruff ve migration kontrolleri gecmelidir.
- `.env`, veritabani, WhatsApp ZIP ve gercek finansal dosyalar artifact veya Git'e girmez.
- Uygulama `127.0.0.1:8000` uzerinde kalir; dis erisim yalniz Cloudflare Tunnel ile saglanir.
- `hesap.mkaracan.com` Cloudflare Access arkasindadir ve sadece hesap sahibinin
  e-posta adresine izin veren `Allow` politikasi kullanir.
- Uygulama ile tunel ayri macOS LaunchAgent servisleridir ve kullanici oturumunda
  otomatik baslar.
- Cloudflare tunel anahtari yalniz kullanicinin `~/Library/LaunchAgents` dizinindeki
  izinleri kisitli plist dosyasinda tutulur; Git'e, belgelere veya loglara yazilmaz.
- Secret degerleri yalniz ortam degiskenlerinden verilir; loglarda payload ve ham mesaj bulunmaz.
- Migration uygulanmadan once yerel DB yedegi kullanici tarafindan alinmalidir.
- Uygulama ici authentication ve multi-tenant ertelenmistir; mevcut dis erisim
  Cloudflare Access ile tek kullaniciya sinirlidir.
- Force push ve yayinlanmis migration tarihcesini yeniden yazmak yasaktir.
