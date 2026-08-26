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

- Legacy panel: `https://hesap.mkaracan.com/`
- V2 onizleme: `https://hesap.mkaracan.com/v2/` (API: `/api/v2`)

## Yerel PostgreSQL pilotu

SQLite varsayilan ve tek yazma otoritesi olarak kalirken PostgreSQL sema, migration ve
kontrat testleri ayri Docker ortami uzerinde calistirilabilir. Gercek parola Git'e
girmez; script tarafindan `.env.postgres.local` dosyasina `0600` izniyle yazilir.

```bash
.venv/bin/python scripts/postgres_local.py setup
```

Bu komut PostgreSQL 17 container'ini baslatir, kalici pilot ve gecici kontrat test
veritabanlarini ayri tutar, pilot semasini Alembic head'e getirir ve PostgreSQL
kontrat/migration testlerini calistirir. Diger komutlar:

```bash
.venv/bin/python scripts/postgres_local.py status
.venv/bin/python scripts/postgres_local.py migrate
.venv/bin/python scripts/postgres_local.py test
.venv/bin/python scripts/postgres_local.py down
```

Varsayilan `55432` portu baska bir yerel servis veya SSH tuneli tarafindan
kullaniliyorsa, mevcut servisi durdurmadan pilot portu degistirilebilir:

```bash
.venv/bin/python scripts/postgres_local.py --port 55433 set-port
```

`down` yalniz container'i durdurur; adlandirilmis Docker volume'unu silmez. Volume veya
veritabani sifirlama icin otomatik/destructive komut bilerek saglanmamistir.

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
