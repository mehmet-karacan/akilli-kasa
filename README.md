# Akilli Kasa

Local-first, moduler monolit bir kisisel finans uygulamasi. Ham kaynaklari kaybetmeden ice aktarir, canonical islemlerle ayirir ve deterministik mutabakat adaylari uretir.

Mimari otorite `belgeler/FINAL_ARCHITECTURE.md`, aktif calisma `AKTIF_GOREV.md`, yol haritasi `PLAN.md` dosyasidir. Gercek finansal veriler ve yerel veritabani Git'e alinmaz.

Lisans karari ertelenmistir.

## Gelistirme

Python 3.12+ ile:

```bash
uv sync --locked --extra dev
uv run pytest --cov
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run python -m akilli_kasa.main
```

Python surumu `.python-version`, tum Python bagimliliklari `uv.lock` ile sabittir.
Pull request ve `main` push'larinda test, coverage, Ruff, mypy, migration ve guvenlik
taramalari otomatik calisir.

Yerel push kapisini etkinlestirmek icin bir kez:

```bash
git config core.hooksPath .githooks
```

Saglik kontrolu: `GET http://127.0.0.1:8000/api/v1/saglik`.
Yerel panel: `http://127.0.0.1:8000/`.
Guvenli uzak panel: `https://hesap.mkaracan.com/` (Cloudflare Access girisi gerekir).

## Desteklenen kaynaklar

`veriler/gelenler/` dizinine WhatsApp ZIP, `.txt`, `.md`, `.pdf`, `.docx`, `.png`,
`.jpg`, `.jpeg`, `.tif`, `.tiff` veya `.webp` dosyalari birakilabilir. Gorseller ve
metin katmani bulunmayan PDF'ler yerel Tesseract OCR ile okunur; macOS kurulumu:

```bash
brew install tesseract tesseract-lang
```

Panelde `Dosyalari tara` kullanildiktan sonra tutar adaylari incelenip gelir veya gider
olarak onaylanir. Sistem kullanici onayi olmadan ham belge kaydini finansal isleme
donusturmez.

## Guvenlik

Gercek finansal dosyalar `veriler/` altinda yerel kalir ve Git tarafindan izlenmez.
Uzak erisim Cloudflare Tunnel uzerinden saglanir ve Cloudflare Access ile hesap
sahibinin e-posta adresine sinirlanir. Uygulama dogrudan internete port acmaz.
Yayin ayarlari icin `belgeler/GUVENLI_YAYIN.md` kontrol edilmelidir.
