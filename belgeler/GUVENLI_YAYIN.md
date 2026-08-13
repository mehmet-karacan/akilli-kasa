# Guvenli Yayin Kontrol Listesi

- Python 3.12 CI testleri, Ruff ve migration kontrolleri gecmelidir.
- `.env`, veritabani, WhatsApp ZIP ve gercek finansal dosyalar artifact veya Git'e girmez.
- Varsayilan servis yalniz yerel arayuze baglanir; public deployment bu surumun kapsami disidir.
- Secret degerleri yalniz ortam degiskenlerinden verilir; loglarda payload ve ham mesaj bulunmaz.
- Migration uygulanmadan once yerel DB yedegi kullanici tarafindan alinmalidir.
- Lisans, authentication, multi-tenant ve public SaaS kararlari ertelenmistir.
- Force push ve yayinlanmis migration tarihcesini yeniden yazmak yasaktir.
