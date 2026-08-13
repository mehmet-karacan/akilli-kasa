# ADR-0012: Cok formatli belge ve yerel OCR

- Tarih: 2026-08-14
- Durum: Kabul Edildi
- Baglam: Finansal kanitlar TXT, PDF, DOCX ve fotograf olarak gelebilir.
- Karar: Metin yerel kutuphanelerle cikarilir; gorsel ve metinsiz PDF icin yerel Tesseract kullanilir.
- Gerekce: Veriyi dis servise gondermeden genis kaynak destegi ve denetlenebilirlik.
- Alternatifler: Bulut OCR ve LLM parser gizlilik ve determinizm nedeniyle reddedildi.
- Sonuclar: OCR sonucu ham kanittir; kullanici onayi olmadan canonical islem olmaz.
