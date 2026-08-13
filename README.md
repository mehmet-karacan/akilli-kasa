# Akilli Kasa

Local-first, moduler monolit bir kisisel finans uygulamasi. Ham kaynaklari kaybetmeden ice aktarir, canonical islemlerle ayirir ve deterministik mutabakat adaylari uretir.

Mimari otorite `belgeler/FINAL_ARCHITECTURE.md`, aktif calisma `AKTIF_GOREV.md`, yol haritasi `PLAN.md` dosyasidir. Gercek finansal veriler ve yerel veritabani Git'e alinmaz.

Lisans karari ertelenmistir.

## Gelistirme

Python 3.12+ ile:

```bash
python -m pip install -e '.[dev]'
pytest
ruff check .
ruff format --check .
python -m akilli_kasa.main
```

Saglik kontrolu: `GET http://127.0.0.1:8000/api/v1/saglik`.
Yerel panel: `http://127.0.0.1:8000/`.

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
Public yayin, authentication ve lisans karari v0 kapsami disindadir. Yayin oncesi
`belgeler/GUVENLI_YAYIN.md` kontrol edilmelidir.
