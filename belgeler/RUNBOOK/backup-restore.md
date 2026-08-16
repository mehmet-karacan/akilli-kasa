# Yerel Yedekleme ve Restore Runbook

## Hedefler

- RPO: en fazla 24 saat.
- RTO: tek kullanicili local profil icin en fazla 4 saat.
- Saklama: 7 gunluk ve 4 haftalik sifreli geri donus noktasi.
- Tatbikat: ayda en az bir kez temiz dizine restore.

## Guvenlik

Yedek parolasi Git'e, `.env` dosyasina, terminal gecmisine veya yedek arsivine yazilmaz.
macOS profilinde parola Keychain servis adi `com.mkaracan.akilli-kasa.backup` ile
repository disinda tutulur. Yedekler `veriler/yedekler/` altinda kalir ve Git tarafindan
yok sayilir.

## Yedek Alma

Uygulama yazma almiyorken veya tutarli SQLite online backup noktasinda:

```bash
export AKILLI_KASA_BACKUP_PASSPHRASE="$(security find-generic-password \
  -a "$USER" -s com.mkaracan.akilli-kasa.backup -w)"
python scripts/backup_local.py \
  --output veriler/yedekler/akilli-kasa-YYYYMMDD.tar.enc
unset AKILLI_KASA_BACKUP_PASSPHRASE
```

Arac SQLite online backup API'sini kullanir; `gelenler`, `arsiv` ve `hatali` kaynak
dizinlerini ayni arsive ekler. Arsiv AES-256-CBC, PBKDF2 ve salt ile sifrelenir. Manifest
her dosyanin boyutunu ve SHA-256 ozetini tasir.

## Temiz Restore Tatbikati

Hedef dizin daha once var olmamalidir:

```bash
export AKILLI_KASA_BACKUP_PASSPHRASE="$(security find-generic-password \
  -a "$USER" -s com.mkaracan.akilli-kasa.backup -w)"
python scripts/restore_local.py \
  --backup veriler/yedekler/akilli-kasa-YYYYMMDD.tar.enc \
  --destination /tmp/akilli-kasa-restore
unset AKILLI_KASA_BACKUP_PASSPHRASE
```

Restore araci hedefi acmadan once path traversal ve sembolik baglari reddeder; acilim
sonrasi manifest hash'lerini ve SQLite `integrity_check` sonucunu dogrular.

## Kabul ve Geri Donus

1. Restore komutu basarili olmalidir.
2. Restore DB migration head'i uygulama head'i ile ayni olmalidir.
3. Yerel baseline araci satir sayilari ve finans invariant'larini onceki baseline ile
   karsilastirmalidir; hassas degerler Git'e veya loga yazilmaz.
4. Tutarsizlikta canli DB uzerine yazilmaz; once yedek secimi ve parola dogrulanir.

Cloud profilinin PostgreSQL PITR, logical export ve R2 reconciliation adimlari P8'de
ayri runbook olarak eklenecektir.
