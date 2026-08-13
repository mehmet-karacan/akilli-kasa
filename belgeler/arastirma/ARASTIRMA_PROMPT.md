# Akıllı Kasa — Teknik Mimari Araştırma Görevi

## Rolün

Kıdemli bir yazılım mimarı ve veri mühendisi gibi davran.

Bu görevde kod yazmanı istemiyorum. Amacın, aşağıda tarif edilen uygulama için uygulanabilir, uzun ömürlü ve gereksiz karmaşıklıktan kaçınan bir teknik mimari araştırması hazırlamak.

Sonuç, daha sonra başka geliştiriciler ve kodlama ajanları tarafından kullanılacak bir **teknik araştırma / mimari değerlendirme dokümanı** olmalıdır.

Güncel teknolojileri ve iyi uygulamaları araştır. Gerektiğinde resmi dokümantasyonları, güvenilir teknik kaynakları ve benzer açık kaynak projeleri incele. Önerilerinin nedenlerini ve alternatiflerini belirt.

---

## Proje: Akıllı Kasa

Akıllı Kasa başlangıçta kişisel/aile finans yönetimi amacıyla geliştirilecek bir uygulamadır.

İleride başka kullanıcıların da kullanabileceği veya ürünleşebilecek şekilde genişletilebilir olması istenmektedir. Ancak ilk sürüm tek kullanıcıya yönelik olduğundan gereksiz SaaS/microservice karmaşıklığı oluşturulmamalıdır.

Temel prensip:

> Önce basit, güvenilir ve modüler bir çekirdek; ihtiyaç doğduğunda ölçeklenebilir mimari.

Uygulamanın dili ve kullanıcıya dönük kavramları ağırlıklı olarak Türkçe olacaktır.

---

# 1. Temel Kullanım Senaryosu

Kullanıcının farklı finansal kaynaklardan gelen dağınık verileri vardır:

- Banka hesap hareketleri
- Kredi kartı hareketleri
- Yemek kartı hareketleri (örneğin Metropol/RESTOPAY)
- WhatsApp grup konuşması dışa aktarımları
- CSV / XLSX
- PDF ekstreler
- Ekran görüntüleri
- Gerektiğinde manuel kayıtlar

Başlangıçta proje içinde bir:

`veriler/gelenler/`

dizini bulunacaktır.

Kullanıcı elindeki ham dosyaları buraya bırakacaktır.

Sistem:

1. Dosyaları keşfetmeli.
2. Dosya türünü belirlemeli.
3. Aynı dosyanın tekrar işlenmesini önlemeli.
4. Ham veriyi mümkün olduğunca kaybetmeden saklamalı.
5. Kaynak kayıtlarını normalize etmeli.
6. Finansal işlemlere dönüştürmeli.
7. Aynı gerçek işlemi temsil eden farklı kaynak kayıtlarını eşleştirebilmelidir.

Örneğin:

Banka:

`SOLAKZADE ECZANESI — 1.170 TL`

WhatsApp:

`İlaçlar: 1170₺`

aynı gerçek harcamanın iki farklı kaynağı olabilir.

Sistem bunları iki harcama olarak saymamalıdır.

---

# 2. WhatsApp Mutabakatı

Aile içinde harcamaların yazıldığı bir WhatsApp grubu bulunmaktadır.

WhatsApp ZIP dışa aktarımı sisteme kaynak olarak verilebilmelidir.

Sistem:

- mesaj tarihini,
- gönderen kişiyi,
- mesaj içeriğini,
- olası tutarı,
- olası harcama açıklamasını

çıkarabilmelidir.

Amaçlardan biri:

> Banka/kredi kartı/yemek kartında görünen bir harcama WhatsApp grubuna daha önce biri tarafından yazılmış mı?

sorusuna cevap verebilmektir.

Aynı kayıt birebir aynı metin olmak zorunda değildir.

Örneğin:

`EBEBEK MAGAZACILIK — 1.990`

ile

`Erzurum e-bebek alışverişi: 1989,84₺`

aynı işlem olabilir.

Bu nedenle fuzzy matching / reconciliation yaklaşımı araştırılmalıdır.

---

# 3. İşlem Modeli

Ham kaynak kayıtları ile sistemin kabul ettiği gerçek finansal işlemler birbirinden ayrılmalıdır.

Örneğin araştırılması düşünülen model:

`KaynakDosya → KaynakKayit → Islem`

Bir `Islem`, birden fazla `KaynakKayit` tarafından desteklenebilir.

Örneğin aynı işlem:

- kredi kartı ekstresinde,
- WhatsApp mesajında

bulunabilir.

Ham kaynak bilgisi hiçbir zaman kaybedilmemelidir.

Bu veri modelinin doğruluğunu değerlendir ve gerekiyorsa daha iyi bir model öner.

---

# 4. İşyeri / Kurum Normalizasyonu

Banka açıklamaları güvenilir bir işyeri adı değildir.

Örneğin:

- `HARMANDALI PİDE VE SİMİ`
- `HARMANDALI PİDE VE SİMİANKARA TR`
- `Harmandalı`

aynı işyerini ifade edebilir.

Sistemde ortak bir:

`Isyeri`

kavramı bulunması düşünülmektedir.

Kullanıcı bir kez:

`HARMANDALI... → Harmandalı Pide`

tanımladığında sistem gelecekte benzer kayıtları otomatik tanıyabilmelidir.

Bu mekanizma için:

- alias,
- pattern,
- normalization,
- rule engine,
- fuzzy matching

yaklaşımlarını değerlendir.

---

# 5. Kategoriler

İşlemler sonradan değiştirilebilir kategorilere bağlanabilmelidir.

Örnek:

Yeme-İçme
- Dışarıda Yemek
- Kahve
- Market

Çocuk
- Giyim
- Sağlık
- Eğitim

Ulaşım
- Yakıt
- Uçak
- Toplu Taşıma

Kategori yapısı kullanıcı tarafından değiştirilebilir olmalıdır.

Geçmiş bir işlemin kategorisi değiştirildiğinde grafikler ve raporlar otomatik olarak yeni sınıflandırmaya göre hesaplanmalıdır.

Önceden hesaplanmış kategori toplamlarının veri kaynağı haline gelmesinden kaçınılması düşünülmektedir.

Bu yaklaşımı değerlendir.

---

# 6. Öğrenilebilir Kurallar

Kullanıcı sistemde bir işlemi tanımladığında bunu gelecekte tekrar yapmak zorunda kalmamalıdır.

Örneğin:

`APPLE.COM/BILL → Apple → raporlama dışında`

veya:

`HARMANDALI PİDE... → Harmandalı Pide → Yeme-İçme`

gibi kurallar oluşabilmelidir.

Ancak yanlış bir kuralın yüzlerce işlemi sessizce yanlış sınıflandırması da önlenmelidir.

Araştır:

- rule engine tasarımı,
- confidence score,
- kullanıcı onayı,
- geçmiş kayıtlara kural uygulama,
- rule priority,
- rule conflict,
- undo/audit trail

konularında nasıl bir yaklaşım uygun olur?

---

# 7. Eşleştirme / Reconciliation Motoru

Bu sistemin kritik bölümlerinden biridir.

İki kaydın aynı finansal işlem olup olmadığını belirlemek için aşağıdaki özellikler kullanılabilir:

- tarih yakınlığı,
- tutar,
- işyeri benzerliği,
- açıklama benzerliği,
- hesap/kart,
- kişi,
- kaynak tipi.

Örneğin tutar birkaç kuruş farklı olabilir.

Eşleştirmede:

- kesin eşleşme,
- muhtemel eşleşme,
- kullanıcı incelemesi,
- eşleşmedi

gibi durumlar düşünülebilir.

Araştır:

- deterministic matching,
- fuzzy matching,
- weighted scoring,
- record linkage,
- entity resolution

yaklaşımlarından hangilerinin bu ölçek için uygun olduğunu değerlendir.

İlk sürümde ML/LLM kullanmadan ne kadar iyi sonuç alınabileceğini özellikle incele.

LLM kullanılmasının gerçekten değer sağlayabileceği noktaları ayrıca belirt.

---

# 8. Hesaplar

Sistem farklı finansal hesapları desteklemelidir.

Örneğin:

- Banka hesabı
- Kredi kartı
- Nakit
- Yemek kartı
- Esnek hesap
- İleride yatırım hesabı

Yemek kartı ayrı ve karmaşık bir finansal domain değildir; normal bir hesap/cüzdan türü olarak değerlendirilebilir.

Hesaplar arasında yapılan transferlerin gider veya gelir olarak yanlış sayılmaması önemlidir.

Uygun veri modelini araştır.

---

# 9. Analiz ve Grafikler

Uygulamanın önemli parçalarından biri finansal analiz ekranı olacaktır.

Özellikle:

- En çok harcama yapılan kategoriler
- En çok harcama yapılan işyerleri
- Aylara göre harcama
- Kategori trendleri
- Gelir/gider trendleri
- Hesap bazında hareketler
- Tanımlanamayan işlemler
- Olağan dışı harcamalar

görülebilmelidir.

Grafiklerin doğrudan canonical işlemler üzerinden dinamik hesaplanması planlanmaktadır.

Analitik sorgular açısından SQLite'ın yeterliliğini değerlendir.

---

# 10. Mevcut Nakit Akışı Modülü

Projede daha önce hazırlanmış bağımsız bir HTML/JavaScript prototipi bulunmaktadır.

Bu prototip:

- maaş,
- kredi kartı borcu,
- krediler,
- esnek hesap,
- sabit giderler,
- gelecek aylardaki nakit akışı

gibi konularda projeksiyon yapmaktadır.

Bu özellik yeni sistemde:

`Planlama / Nakit Akışı`

modülü olarak korunacaktır.

Ancak mevcut frontend içindeki hesaplama mantığının zamanla backend/domain katmanına taşınması düşünülmektedir.

Bu yaklaşımı değerlendir.

---

# 11. Teknik Başlangıç Tercihleri

Şu teknoloji seti düşünülmektedir:

Backend:
- Python
- FastAPI
- SQLAlchemy

Veritabanı:
- SQLite

Frontend:
- Başlangıçta mevcut HTML/CSS/JavaScript panel
- İleride gerekirse React/Vue/Svelte veya başka bir frontend

Deployment:
- Başlangıçta yerel kullanım
- Daha sonra kullanıcının kendi domaininde yayınlama ihtimali

Veritabanı ileride gerekirse PostgreSQL'e taşınabilir.

Bu teknoloji seçimlerini eleştirel değerlendir.

Özellikle:

- SQLite uygun mu?
- SQLAlchemy doğru seçim mi?
- Alembic ilk günden kullanılmalı mı?
- FastAPI gerekli mi, yoksa erken mi?
- Repository pattern gerekli mi?
- Pydantic modellerinin sınırı nerede olmalı?
- Service/domain katmanı nasıl ayrılmalı?
- Async SQLAlchemy gerekli mi?
- SQLite WAL kullanılmalı mı?

sorularına cevap ver.

Overengineering'den özellikle kaçın.

---

# 12. Dosya İçe Aktarma Mimarisi

`veriler/gelenler/` dizini ileride çok farklı dosya tipleri içerebilir.

Parser yapısının genişletilebilir olması gerekir.

Örneğin:

`Parser`
- WhatsAppParser
- CsvParser
- ExcelParser
- BankaEkstreParser
- YemekKartiParser
- PdfParser

gibi bir plugin/adapter yaklaşımı düşünülebilir.

Her parser ortak bir çıktı sözleşmesine sahip olabilir.

Bu yaklaşımı değerlendir ve uygulanabilir bir parser mimarisi öner.

Ayrıca:

- dosya fingerprint/hash,
- tekrar import,
- parser versiyonu,
- başarısız import,
- kısmi import,
- yeniden işleme,
- ham dosyanın arşivlenmesi

konularını değerlendir.

---

# 13. Güvenlik ve Gizlilik

Bu sistem:

- banka hareketleri,
- hesap bakiyeleri,
- kredi borçları,
- WhatsApp konuşmaları,
- kişisel finans bilgileri

içerecektir.

Başlangıçta local-first olacaktır ancak ileride bir domain üzerinden yayınlanabilir.

Araştır:

- `.gitignore`
- secret yönetimi
- dosya depolama
- veritabanı yedekleme
- HTTPS
- authentication
- session/cookie güvenliği
- hassas loglar
- kişisel verilerin repository'ye yanlışlıkla commit edilmesi
- yüklenen dosyaların güvenliği

konularında başlangıçtan itibaren alınması gereken makul önlemleri belirt.

Kurumsal seviyede gereksiz güvenlik karmaşıklığı önermeden, gerçek riskleri kapsa.

---

# 14. Test Stratejisi

Özellikle finansal verilerde yanlış eşleştirme veya çift sayım ciddi problemdir.

Aşağıdaki alanlar için test yaklaşımı öner:

- parser testleri,
- normalization testleri,
- reconciliation testleri,
- duplicate detection,
- rule engine,
- finansal toplamlar,
- API,
- migration.

Gerçek banka verilerini repository'ye koymadan nasıl iyi fixture/test verisi üretilebileceğini açıkla.

---

# 15. Repo ve Dokümantasyon Yapısı

Proje için şu yaklaşım düşünülmektedir:

Kökte:

- `README.md`
- `AGENTS.md`
- `AKTIF_GOREV.md`
- `YOL_HARITASI.md`

Kalıcı teknik belgeler:

`belgeler/`

altında tutulacaktır.

Örneğin:

- `belgeler/mimari.md`
- `belgeler/veri_modeli.md`
- `belgeler/eslestirme.md`
- `belgeler/ice_aktarma.md`
- `belgeler/kararlar.md`

`AGENTS.md`, kodlama ajanlarına projenin çalışma kurallarını ve hangi belgeleri okumaları gerektiğini söyleyecektir.

`AKTIF_GOREV.md`, o anda yapılan işi tutacaktır.

`YOL_HARITASI.md`, sürüm/milestone seviyesinde ilerlemeyi gösterecektir.

Bu yapıyı değerlendir ve gerekiyorsa sadeleştir veya geliştir.

---

# 16. CLI / Kodlama Ajanları

Projede ileride CLI üzerinden çalışan kodlama ajanları kullanılacaktır.

Birden fazla ajan zaman içinde projeye girip çıkabilir.

Bu nedenle:

- ajanların hangi dosyaları ilk okumaları gerektiği,
- aktif görevin nasıl tanımlanması gerektiği,
- mimari kararların nasıl korunacağı,
- aynı anda yapılan değişikliklerde çakışmanın nasıl azaltılacağı,
- görevlerin ne büyüklükte bölünmesi gerektiği,
- testlerin ajanlar için nasıl bir güvenlik ağı oluşturacağı

konularında öneriler sun.

---

# 17. Araştırılması İstenen Benzer Projeler

GitHub ve açık kaynak ekosisteminde güncel projeleri araştır.

Özellikle şu kategorilere bak:

- personal finance manager
- expense tracker
- transaction importer
- bank statement parser
- financial reconciliation
- transaction categorization
- merchant normalization
- self-hosted finance
- local-first personal finance

Firefly III, Actual Budget, Maybe Finance ve benzeri projeler uygunsa incele; ancak bunlarla sınırlı kalma.

Her proje için yalnızca özellik listesi çıkarma.

Şunları araştır:

- Bizim kullanabileceğimiz mimari fikir nedir?
- Hangi problemi iyi çözmüş?
- Hangi yaklaşım bizim ölçeğimiz için fazla karmaşık?
- Kod veya kütüphane seviyesinde yeniden kullanılabilecek bir şey var mı?
- Lisans durumu ileride ürünleşme ihtimali açısından sorun oluşturabilir mi?

---

# 18. Özellikle Cevaplanmasını İstediğim Sorular

Raporun sonunda net cevaplar ver:

1. Bu sistem için önerdiğin genel mimari nedir?
2. İlk sürümde hangi katmanlar gerçekten gerekli?
3. Hangi katmanlar şimdilik yapılmamalı?
4. SQLite ile başlamalı mıyız?
5. PostgreSQL'e geçişi kolaylaştırmak için bugün ne yapmalıyız?
6. Ham kayıt ile canonical işlem ayrımı doğru mu?
7. İşlem eşleştirme algoritmasının v1 tasarımı nasıl olmalı?
8. Merchant/işyeri normalizasyonu nasıl yapılmalı?
9. Kullanıcının öğrettiği kurallar nasıl saklanmalı?
10. WhatsApp reconciliation nasıl modellenmeli?
11. Parser altyapısı nasıl genişletilebilir tutulmalı?
12. UI backend'den nasıl ayrılmalı?
13. Mevcut HTML prototipi nasıl değerlendirilmelidir?
14. İlk 5 geliştirme milestone'u ne olmalı?
15. İlk kodlama görevleri hangi sırada verilmelidir?
16. Bu tasarımda gördüğün en büyük 10 teknik risk nedir?
17. Hangi konularda özellikle overengineering yapma riski vardır?
18. İleride çok kullanıcılı/ürün haline gelirse hangi parçalar değişmek zorunda kalır?
19. Bugün alınacak hangi mimari kararlar ürünleşmeyi kolaylaştırır?
20. Bugün alınacak hangi kararlar bizi gereksiz yere yavaşlatır?

---

# Çıktı Formatı

Sonucu kapsamlı bir `.docx` teknik araştırma raporu olarak hazırla.

Raporun önerilen yapısı:

1. Yönetici Özeti
2. Problem Tanımı
3. Önerilen Mimari
4. Domain ve Veri Modeli
5. İçe Aktarma Mimarisi
6. Reconciliation / Eşleştirme
7. İşyeri ve Kategori Normalizasyonu
8. Kural Sistemi
9. Veritabanı ve Kalıcılık
10. API ve Backend
11. Frontend Yaklaşımı
12. Analiz ve Raporlama
13. Güvenlik
14. Test Stratejisi
15. Repo ve Ajan Çalışma Düzeni
16. Benzer Açık Kaynak Projeler
17. Alternatif Teknolojiler
18. Teknik Riskler
19. Overengineering Uyarıları
20. Önerilen Milestone'lar
21. İlk Kodlama Görevleri
22. Sonuç ve Net Tavsiyeler