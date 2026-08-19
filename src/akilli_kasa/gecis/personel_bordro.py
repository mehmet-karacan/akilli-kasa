from __future__ import annotations

import hashlib
import mimetypes
import uuid as uuid_lib
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.analiz.service import bordro_ozeti
from akilli_kasa.domain.models import Bordro, KaynakDosya, UcretBildirimi
from akilli_kasa.kimlik.models import Kisi, Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.normalizasyon import metin_normalize
from akilli_kasa.personel.models import (
    BordroKalemi,
    BordroKaydi,
    BordroYanHak,
    Istihdam,
    Personel,
    UcretBildirimiEslesmesi,
    UcretBildirimiKaniti,
    UcretSozlesmesi,
    YanHakTanimi,
)

PERSONEL_UUID_NAMESPACE = uuid_lib.UUID("99f4094a-a17d-41d0-b41a-92ff33a13738")
ISTIHDAM_UUID_NAMESPACE = uuid_lib.UUID("783c6ce2-2f76-4909-a3b5-d1927ee92d9c")
BORDRO_UUID_NAMESPACE = uuid_lib.UUID("81bcf5e1-83f0-4784-aa0f-a791ec4f47fa")
BORDRO_KALEMI_UUID_NAMESPACE = uuid_lib.UUID("987149d8-7af7-4e62-afda-63ecb56c2b44")
YAN_HAK_TANIMI_UUID_NAMESPACE = uuid_lib.UUID("f165be38-9368-48c3-8a5c-841157565737")
BORDRO_YAN_HAK_UUID_NAMESPACE = uuid_lib.UUID("ce37064c-7718-4634-85c0-b9dba44bd8f3")
UCRET_KANITI_UUID_NAMESPACE = uuid_lib.UUID("1ad33cb5-56c4-4237-b7ce-23be8cf4d085")
UCRET_SOZLESMESI_UUID_NAMESPACE = uuid_lib.UUID("2e385d14-ff42-44fb-a0a8-13e606d119d7")
UCRET_ESLESMESI_UUID_NAMESPACE = uuid_lib.UUID("338f85ae-3ab9-4a2e-90f6-ce9de43e8291")


class PersonelBordroAktarimHatasi(RuntimeError):
    """Personel/bordro aktarim kapsam veya mutabakat ihlalini bildirir."""


@dataclass(frozen=True)
class PersonelBordroEslemesi:
    kisi_uuid: uuid_lib.UUID
    isveren_kurum_uuid: uuid_lib.UUID


@dataclass
class PersonelBordroAktarimSonucu:
    eklenen: dict[str, int] = field(default_factory=dict)
    kaynak_sayilari: dict[str, int] = field(default_factory=dict)
    hedef_sayilari: dict[str, int] = field(default_factory=dict)
    uuid_set_hashleri: dict[str, str] = field(default_factory=dict)
    yetim_fk_sayisi: int = 0
    bilinmeyen_kalem_sayisi: int = 0
    eslesmeyen_kanit_sayisi: int = 0
    api_mutabakati: bool = False
    canonical_islem_degismedi: bool = False


@dataclass(frozen=True)
class KalemSozlesmesi:
    kod: str
    tur: str
    deger_turu: str
    etki: str


KALEM_SOZLUGU: dict[tuple[str, str], KalemSozlesmesi] = {
    ("kazanclar", "Aylık Net Ücret"): KalemSozlesmesi(
        "AYLIK_NET_UCRET", "KAZANC", "TUTAR", "BILGI"
    ),
    ("kazanclar", "Aylık Brüt Ücret"): KalemSozlesmesi(
        "AYLIK_BRUT_UCRET", "KAZANC", "TUTAR", "BRUT_BILGI"
    ),
    ("kazanclar", "Özel Ödül"): KalemSozlesmesi("OZEL_ODUL_NET", "KAZANC", "TUTAR", "NET_ARTIRIR"),
    ("calisma", "SGK Günleri"): KalemSozlesmesi("SGK_GUN", "CALISMA", "GUN", "BILGI"),
    ("calisma", "Genel Tatil Günü"): KalemSozlesmesi("GENEL_TATIL_GUN", "CALISMA", "GUN", "BILGI"),
    ("calisma", "Normal Gün"): KalemSozlesmesi("NORMAL_GUN", "CALISMA", "GUN", "BILGI"),
    ("calisma", "Hafta Sonu"): KalemSozlesmesi("HAFTA_SONU_GUN", "CALISMA", "GUN", "BILGI"),
    ("yan_haklar", "Yol Desteği"): KalemSozlesmesi("YAN_HAK_YOL_NET", "KAZANC", "TUTAR", "BILGI"),
    ("yan_haklar", "İnternet Desteği"): KalemSozlesmesi(
        "YAN_HAK_INTERNET_NET", "KAZANC", "TUTAR", "BILGI"
    ),
    ("yan_haklar", "Yemek Kartı"): KalemSozlesmesi(
        "YAN_HAK_YEMEK_KARTI", "KAZANC", "TUTAR", "BILGI"
    ),
    ("yan_haklar", "Sağlık Vakfı"): KalemSozlesmesi("YAN_HAK_SAGLIK", "KAZANC", "TUTAR", "BILGI"),
    ("matrah_ve_kesintiler", "SGK Matrahı"): KalemSozlesmesi(
        "SGK_MATRAHI", "MATRAH", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "Gelir Vergisi Matrahı"): KalemSozlesmesi(
        "GELIR_VERGISI_MATRAHI", "MATRAH", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "Damga Vergisi Matrahı"): KalemSozlesmesi(
        "DAMGA_VERGISI_MATRAHI", "MATRAH", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "SGK İşçi Primi"): KalemSozlesmesi(
        "SGK_ISCI_PRIMI", "YASAL_KESINTI", "TUTAR", "NET_AZALTIR"
    ),
    ("matrah_ve_kesintiler", "SGK İşçi İşsizlik Primi"): KalemSozlesmesi(
        "SGK_ISCI_ISSIZLIK_PRIMI", "YASAL_KESINTI", "TUTAR", "NET_AZALTIR"
    ),
    ("matrah_ve_kesintiler", "Gelir Vergisi"): KalemSozlesmesi(
        "GELIR_VERGISI", "YASAL_KESINTI", "TUTAR", "NET_AZALTIR"
    ),
    ("matrah_ve_kesintiler", "Damga Vergisi"): KalemSozlesmesi(
        "DAMGA_VERGISI", "YASAL_KESINTI", "TUTAR", "NET_AZALTIR"
    ),
    ("matrah_ve_kesintiler", "SGK İşveren Primi"): KalemSozlesmesi(
        "SGK_ISVEREN_PRIMI", "BILGI", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "SGK İşveren İşsizlik Primi"): KalemSozlesmesi(
        "SGK_ISVEREN_ISSIZLIK_PRIMI", "BILGI", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "Ödenecek SGK İşveren Primi"): KalemSozlesmesi(
        "ODENECEK_SGK_ISVEREN_PRIMI", "BILGI", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "Hazine Teşviği"): KalemSozlesmesi(
        "HAZINE_TESVIGI_5510", "BILGI", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "Asgari Ücret Gelir Vergisi İndirimi"): KalemSozlesmesi(
        "ASGARI_UCRET_GV_INDIRIMI", "BILGI", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "Asgari Ücret Damga Vergisi İndirimi"): KalemSozlesmesi(
        "ASGARI_UCRET_DV_INDIRIMI", "BILGI", "TUTAR", "BRUT_BILGI"
    ),
    ("matrah_ve_kesintiler", "Özel Sağlık Sigortası"): KalemSozlesmesi(
        "OZEL_SAGLIK_SIGORTASI", "BILGI", "TUTAR", "BRUT_BILGI"
    ),
    ("ek_kesintiler", "İnternet Desteği Kesintisi"): KalemSozlesmesi(
        "INTERNET_DESTEGI_KESINTISI", "EK_KESINTI", "TUTAR", "NET_AZALTIR"
    ),
    ("ek_kesintiler", "Yemek Kartı Ayni"): KalemSozlesmesi(
        "YEMEK_KARTI_AYNI_KESINTI", "EK_KESINTI", "TUTAR", "NET_AZALTIR"
    ),
    ("ek_kesintiler", "Sağlık Vakfı Ayni"): KalemSozlesmesi(
        "SAGLIK_VAKFI_AYNI_KESINTI", "EK_KESINTI", "TUTAR", "NET_AZALTIR"
    ),
    ("ek_kesintiler", "Birikim"): KalemSozlesmesi(
        "BIRIKIM_KESINTISI", "EK_KESINTI", "TUTAR", "NET_AZALTIR"
    ),
}

YAN_HAK_META = {
    "YAN_HAK_YOL_NET": ("YOL", "NAKIT"),
    "YAN_HAK_INTERNET_NET": ("INTERNET", "NAKIT"),
    "YAN_HAK_YEMEK_KARTI": ("YEMEK", "KART_CUZDAN"),
    "YAN_HAK_SAGLIK": ("SAGLIK", "DIGER"),
}


def _uuid5(namespace: uuid_lib.UUID, value: str) -> uuid_lib.UUID:
    return uuid_lib.uuid5(namespace, value)


def _uuid_hash(values: list[object] | set[object]) -> str:
    content = "\n".join(sorted(str(value) for value in values)).encode()
    return hashlib.sha256(content).hexdigest()


def _increment(result: PersonelBordroAktarimSonucu, table: str) -> None:
    result.eklenen[table] = result.eklenen.get(table, 0) + 1


def _migration_user_id(target: Session) -> int:
    user_id = target.scalar(
        select(Kullanici.id).where(
            Kullanici.kullanici_adi == "migration", Kullanici.kullanici_turu == "SISTEM"
        )
    )
    if user_id is None:
        raise PersonelBordroAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(user_id)


def _period(value: str) -> date:
    try:
        parsed = datetime.strptime(value, "%Y-%m").date()
    except ValueError as exc:
        raise PersonelBordroAktarimHatasi("Gecersiz legacy bordro donemi") from exc
    return parsed.replace(day=1)


def _legacy_items(row: Bordro) -> list[tuple[str, str, KalemSozlesmesi, Decimal]]:
    payload = row.kalemler or {}
    expected_groups = {group for group, _name in KALEM_SOZLUGU}
    unknown_groups = set(payload) - expected_groups - {"ozel_odul_net", "yemek_yardimi_net"}
    if unknown_groups:
        raise PersonelBordroAktarimHatasi("Bilinmeyen bordro kalem grubu bulundu")
    items: list[tuple[str, str, KalemSozlesmesi, Decimal]] = []
    for group in expected_groups:
        group_payload = payload.get(group, {})
        if not isinstance(group_payload, dict):
            raise PersonelBordroAktarimHatasi("Bordro kalem grubu nesne degil")
        for name, raw_value in group_payload.items():
            contract = KALEM_SOZLUGU.get((group, name))
            if contract is None:
                raise PersonelBordroAktarimHatasi("Bilinmeyen bordro kalemi bulundu")
            value = Decimal(str(raw_value))
            if value < 0:
                raise PersonelBordroAktarimHatasi("Negatif bordro kalemi bulundu")
            items.append((group, name, contract, value))

    copies = (
        ("ozel_odul_net", "kazanclar", "Özel Ödül"),
        ("yemek_yardimi_net", "yan_haklar", "Yemek Kartı"),
    )
    for copy_key, group, name in copies:
        if copy_key in payload:
            copied = Decimal(str(payload[copy_key]))
            grouped = Decimal(str(payload.get(group, {}).get(name, "0")))
            # Eski parser ust uyumluluk alanini eslesme bulamazsa mekanik sifirla
            # dolduruyordu. Grup icindeki kaynakli kalem varken bu sifir kanit degildir.
            if copied != 0 and copied != grouped:
                raise PersonelBordroAktarimHatasi("Legacy uyumluluk kopyasi farkli")
    return sorted(items, key=lambda item: item[2].kod)


def _find_evidence_files(root: Path, hashes: set[str]) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for path in root.rglob("*"):
        if not path.is_file() or path.name in {"README.md", ".gitkeep"}:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in hashes:
            if digest in found and found[digest] != path:
                raise PersonelBordroAktarimHatasi("Ayni kanit hash'i birden cok dosyada bulundu")
            found[digest] = path
    if found.keys() != hashes:
        raise PersonelBordroAktarimHatasi("Yerel bordro kaniti eksik")
    return found


def _source_file(
    target: Session,
    *,
    digest: str,
    path: Path,
    evidence_root: Path,
    source_type: str,
    source_uuid: uuid_lib.UUID | None,
) -> KaynakDosya:
    existing = target.scalar(select(KaynakDosya).where(KaynakDosya.sha256 == digest))
    if existing is not None:
        return existing
    try:
        stored_path = str(path.relative_to(evidence_root.parent))
    except ValueError:
        stored_path = path.name
    row = KaynakDosya(
        sha256=digest,
        orijinal_ad=path.name,
        saklanan_yol=stored_path,
        kaynak_turu=source_type,
        mime_turu=mimetypes.guess_type(path.name)[0],
        boyut_bayt=path.stat().st_size,
        durum="ISLENDI",
        parser_adi="BordroServisi",
        parser_surumu="legacy-1",
        uuid=source_uuid or uuid_lib.uuid4(),
    )
    target.add(row)
    target.flush()
    return row


def _resolve_scope(
    source: Session,
    target: Session,
    mapping: PersonelBordroEslemesi,
) -> tuple[Kisi, Kurum, list[Bordro], list[UcretBildirimi]]:
    person = target.scalar(select(Kisi).where(Kisi.uuid == mapping.kisi_uuid))
    employer = target.scalar(select(Kurum).where(Kurum.uuid == mapping.isveren_kurum_uuid))
    payrolls = list(source.scalars(select(Bordro).order_by(Bordro.donem, Bordro.id)))
    notices = list(source.scalars(select(UcretBildirimi).order_by(UcretBildirimi.id)))
    if person is None or employer is None:
        raise PersonelBordroAktarimHatasi("Acik kisi veya isveren eslemesi hedefte bulunamadi")
    if not payrolls:
        raise PersonelBordroAktarimHatasi("Aktarilacak bordro bulunamadi")
    employer_keys = {metin_normalize(row.isveren) for row in payrolls}
    if employer_keys != {metin_normalize(employer.kisa_ad)}:
        raise PersonelBordroAktarimHatasi("Legacy isveren acik kurum eslemesiyle uyusmuyor")
    return person, employer, payrolls, notices


def _ensure_personnel_and_employment(
    target: Session,
    person: Kisi,
    employer: Kurum,
    first_period: date,
    creator_id: int,
    result: PersonelBordroAktarimSonucu,
) -> tuple[Personel, Istihdam]:
    personnel_uuid = _uuid5(PERSONEL_UUID_NAMESPACE, str(person.uuid))
    personnel = target.scalar(select(Personel).where(Personel.uuid == personnel_uuid))
    if personnel is None:
        personnel = Personel(
            kisi_id=person.id,
            personel_kodu=None,
            durum="AKTIF",
            ilk_ise_giris_tarihi=None,
            son_isten_ayrilis_tarihi=None,
            aciklama=None,
            uuid=personnel_uuid,
            olusturan_kullanici_id=creator_id,
            versiyon_no=1,
        )
        target.add(personnel)
        target.flush()
        _increment(result, "personel")
    elif personnel.kisi_id != person.id:
        raise PersonelBordroAktarimHatasi("Ayni UUID icin personel bagi farkli")

    employment_uuid = _uuid5(
        ISTIHDAM_UUID_NAMESPACE, f"{person.uuid}:{employer.uuid}:{first_period.isoformat()}"
    )
    employment = target.scalar(select(Istihdam).where(Istihdam.uuid == employment_uuid))
    if employment is None:
        employment = Istihdam(
            personel_id=personnel.id,
            isveren_kurum_id=employer.id,
            kurum_birimi_id=None,
            istihdam_referansi=None,
            durum="AKTIF",
            baslangic_tarihi=first_period,
            bitis_tarihi=None,
            unvan=None,
            aciklama=(
                "Kaynak kapsaminda bilinen ilk bordro donemi; gercek ise giris tarihi degildir."
            ),
            uuid=employment_uuid,
            olusturan_kullanici_id=creator_id,
            versiyon_no=1,
        )
        target.add(employment)
        target.flush()
        _increment(result, "istihdam")
    elif (employment.personel_id, employment.isveren_kurum_id, employment.baslangic_tarihi) != (
        personnel.id,
        employer.id,
        first_period,
    ):
        raise PersonelBordroAktarimHatasi("Ayni UUID icin istihdam verisi farkli")
    return personnel, employment


def _ensure_benefit_definitions(
    target: Session,
    employment: Istihdam,
    payrolls: list[Bordro],
    creator_id: int,
    result: PersonelBordroAktarimSonucu,
) -> dict[str, YanHakTanimi]:
    first_seen: dict[str, tuple[date, str]] = {}
    for payroll in payrolls:
        for group, name, contract, _value in _legacy_items(payroll):
            if group == "yan_haklar":
                candidate = (_period(payroll.donem), name)
                first_seen[contract.kod] = min(first_seen.get(contract.kod, candidate), candidate)
    definitions: dict[str, YanHakTanimi] = {}
    for code, (start, name) in sorted(first_seen.items()):
        benefit_type, provision = YAN_HAK_META[code]
        row_uuid = _uuid5(YAN_HAK_TANIMI_UUID_NAMESPACE, f"{employment.uuid}:{code}:{start}")
        row = target.scalar(select(YanHakTanimi).where(YanHakTanimi.uuid == row_uuid))
        if row is None:
            row = YanHakTanimi(
                istihdam_id=employment.id,
                saglayici_kurum_id=None,
                yan_hak_kodu=code,
                yan_hak_turu=benefit_type,
                saglama_bicimi=provision,
                durum="AKTIF",
                gecerlilik_baslangic_tarihi=start,
                gecerlilik_bitis_tarihi=None,
                ad=name,
                aciklama=None,
                uuid=row_uuid,
                olusturan_kullanici_id=creator_id,
                versiyon_no=1,
            )
            target.add(row)
            target.flush()
            _increment(result, "yan_hak_tanimi")
        definitions[code] = row
    return definitions


def _ensure_payrolls(
    target: Session,
    employment: Istihdam,
    payrolls: list[Bordro],
    files: dict[str, Path],
    evidence_root: Path,
    definitions: dict[str, YanHakTanimi],
    creator_id: int,
    result: PersonelBordroAktarimSonucu,
    source_file_uuids: dict[str, uuid_lib.UUID],
) -> dict[str, BordroKalemi]:
    lines_by_code_and_period: dict[str, BordroKalemi] = {}
    for source_row in payrolls:
        source_file = _source_file(
            target,
            digest=source_row.kaynak_sha256,
            path=files[source_row.kaynak_sha256],
            evidence_root=evidence_root,
            source_type="BORDRO",
            source_uuid=source_file_uuids.get(source_row.kaynak_sha256),
        )
        payroll_uuid = _uuid5(BORDRO_UUID_NAMESPACE, source_row.kaynak_sha256)
        payroll = target.scalar(select(BordroKaydi).where(BordroKaydi.uuid == payroll_uuid))
        expected = (
            employment.id,
            source_file.id,
            _period(source_row.donem),
            source_row.aylik_net_ucret,
            source_row.aylik_brut_ucret,
            source_row.kazanc_toplami,
            source_row.yasal_kesintiler,
            source_row.ek_kesintiler,
            source_row.toplam_odenen,
        )
        if payroll is None:
            payroll = BordroKaydi(
                istihdam_id=employment.id,
                kaynak_dosya_id=source_file.id,
                onceki_bordro_kaydi_id=None,
                donem_tarihi=_period(source_row.donem),
                revizyon_no=1,
                durum="ONAYLANDI",
                aylik_net_ucret_tutari=source_row.aylik_net_ucret,
                aylik_brut_ucret_tutari=source_row.aylik_brut_ucret,
                kazanc_toplam_tutari=source_row.kazanc_toplami,
                yasal_kesinti_toplam_tutari=source_row.yasal_kesintiler,
                ek_kesinti_toplam_tutari=source_row.ek_kesintiler,
                toplam_odenen_tutari=source_row.toplam_odenen,
                para_birimi="TRY",
                aciklama=None,
                uuid=payroll_uuid,
                olusturulma_zamani=source_row.olusturulma_zamani,
                olusturan_kullanici_id=creator_id,
                versiyon_no=1,
            )
            target.add(payroll)
            target.flush()
            _increment(result, "bordro_kaydi")
        elif (
            payroll.istihdam_id,
            payroll.kaynak_dosya_id,
            payroll.donem_tarihi,
            payroll.aylik_net_ucret_tutari,
            payroll.aylik_brut_ucret_tutari,
            payroll.kazanc_toplam_tutari,
            payroll.yasal_kesinti_toplam_tutari,
            payroll.ek_kesinti_toplam_tutari,
            payroll.toplam_odenen_tutari,
        ) != expected:
            raise PersonelBordroAktarimHatasi("Ayni UUID icin bordro verisi farkli")

        for sequence, (group, name, contract, value) in enumerate(
            _legacy_items(source_row), start=1
        ):
            line_uuid = _uuid5(BORDRO_KALEMI_UUID_NAMESPACE, f"{payroll_uuid}:{contract.kod}")
            line = target.scalar(select(BordroKalemi).where(BordroKalemi.uuid == line_uuid))
            if line is None:
                line = BordroKalemi(
                    bordro_kaydi_id=payroll.id,
                    kaynak_kayit_id=None,
                    kalem_kodu=contract.kod,
                    kalem_turu=contract.tur,
                    deger_turu=contract.deger_turu,
                    bordro_etkisi=contract.etki,
                    sira_no=sequence,
                    tutar=value if contract.deger_turu == "TUTAR" else None,
                    sayisal_deger=value if contract.deger_turu != "TUTAR" else None,
                    metin_degeri=None,
                    para_birimi="TRY" if contract.deger_turu == "TUTAR" else None,
                    ad=name,
                    aciklama=None,
                    uuid=line_uuid,
                    olusturan_kullanici_id=creator_id,
                )
                target.add(line)
                target.flush()
                _increment(result, "bordro_kalemi")
            lines_by_code_and_period[f"{source_row.donem}:{contract.kod}"] = line
            if group != "yan_haklar":
                continue
            benefit_uuid = _uuid5(BORDRO_YAN_HAK_UUID_NAMESPACE, str(line_uuid))
            benefit = target.scalar(select(BordroYanHak).where(BordroYanHak.uuid == benefit_uuid))
            if benefit is None:
                target.add(
                    BordroYanHak(
                        bordro_kaydi_id=payroll.id,
                        yan_hak_tanimi_id=definitions[contract.kod].id,
                        bordro_kalemi_id=line.id,
                        tahakkuk_tutari=value,
                        para_birimi="TRY",
                        aciklama=None,
                        uuid=benefit_uuid,
                        olusturan_kullanici_id=creator_id,
                    )
                )
                _increment(result, "bordro_yan_hak")
    target.flush()
    return lines_by_code_and_period


def _notice_date(row: UcretBildirimi) -> date | None:
    value = row.gecerlilik_tarihi or row.belge_tarihi
    return value.date() if value is not None else None


def _ensure_notices(
    target: Session,
    employment: Istihdam,
    notices: list[UcretBildirimi],
    files: dict[str, Path],
    evidence_root: Path,
    lines: dict[str, BordroKalemi],
    creator_id: int,
    result: PersonelBordroAktarimSonucu,
    source_file_uuids: dict[str, uuid_lib.UUID],
) -> None:
    raise_notices = sorted(
        (row for row in notices if row.tur == "UCRET_ARTISI"),
        key=lambda row: (_notice_date(row) or date.max, row.id),
    )
    contracts: dict[str, UcretSozlesmesi] = {}
    previous: UcretSozlesmesi | None = None
    for revision, source_row in enumerate(raise_notices, start=1):
        effective_date = _notice_date(source_row)
        if effective_date is None:
            raise PersonelBordroAktarimHatasi("Ucret artisi gecerlilik tarihi eksik")
        source_file = _source_file(
            target,
            digest=source_row.kaynak_sha256,
            path=files[source_row.kaynak_sha256],
            evidence_root=evidence_root,
            source_type="UCRET_BILDIRIMI",
            source_uuid=source_file_uuids.get(source_row.kaynak_sha256),
        )
        contract_uuid = _uuid5(UCRET_SOZLESMESI_UUID_NAMESPACE, source_row.kaynak_sha256)
        contract = target.scalar(
            select(UcretSozlesmesi).where(UcretSozlesmesi.uuid == contract_uuid)
        )
        if contract is None:
            contract = UcretSozlesmesi(
                istihdam_id=employment.id,
                kaynak_dosya_id=source_file.id,
                yerine_gectigi_ucret_sozlesmesi_id=previous.id if previous else None,
                revizyon_no=revision,
                ucret_turu="AYLIK",
                durum="ONAYLANDI",
                gecerlilik_baslangic_tarihi=effective_date,
                gecerlilik_bitis_tarihi=None,
                brut_ucret_tutari=None,
                net_ucret_tutari=source_row.net_tutar,
                para_birimi=source_row.para_birimi,
                aciklama=None,
                uuid=contract_uuid,
                olusturulma_zamani=source_row.olusturulma_zamani,
                olusturan_kullanici_id=creator_id,
                versiyon_no=1,
            )
            target.add(contract)
            target.flush()
            _increment(result, "ucret_sozlesmesi")
        contracts[source_row.kaynak_sha256] = contract
        previous = contract

    for source_row in notices:
        source_file = _source_file(
            target,
            digest=source_row.kaynak_sha256,
            path=files[source_row.kaynak_sha256],
            evidence_root=evidence_root,
            source_type="UCRET_BILDIRIMI",
            source_uuid=source_file_uuids.get(source_row.kaynak_sha256),
        )
        evidence_uuid = _uuid5(UCRET_KANITI_UUID_NAMESPACE, source_row.kaynak_sha256)
        evidence = target.scalar(
            select(UcretBildirimiKaniti).where(UcretBildirimiKaniti.uuid == evidence_uuid)
        )
        if evidence is None:
            evidence = UcretBildirimiKaniti(
                istihdam_id=employment.id,
                kaynak_dosya_id=source_file.id,
                bildirim_turu=source_row.tur,
                belge_tarihi=source_row.belge_tarihi.date() if source_row.belge_tarihi else None,
                gecerlilik_tarihi=(
                    source_row.gecerlilik_tarihi.date() if source_row.gecerlilik_tarihi else None
                ),
                oran=source_row.oran,
                net_tutari=source_row.net_tutar,
                para_birimi=source_row.para_birimi,
                aciklama=source_row.aciklama,
                uuid=evidence_uuid,
                olusturulma_zamani=source_row.olusturulma_zamani,
                olusturan_kullanici_id=creator_id,
            )
            target.add(evidence)
            target.flush()
            _increment(result, "ucret_bildirimi_kaniti")

        contract = contracts.get(source_row.kaynak_sha256)
        line: BordroKalemi | None = None
        if source_row.tur == "PRIM_OZEL_ODUL":
            dated_period = (
                source_row.belge_tarihi.strftime("%Y-%m") if source_row.belge_tarihi else None
            )
            line = lines.get(f"{dated_period}:OZEL_ODUL_NET") if dated_period else None
            if line is None:
                candidates = [
                    value for key, value in lines.items() if key.endswith(":OZEL_ODUL_NET")
                ]
                line = candidates[0] if len(candidates) == 1 else None
        if contract is None and line is None:
            result.eslesmeyen_kanit_sayisi += 1
            continue
        match_uuid = _uuid5(UCRET_ESLESMESI_UUID_NAMESPACE, str(evidence_uuid))
        match = target.scalar(
            select(UcretBildirimiEslesmesi).where(UcretBildirimiEslesmesi.uuid == match_uuid)
        )
        if match is None:
            target.add(
                UcretBildirimiEslesmesi(
                    ucret_bildirimi_kaniti_id=evidence.id,
                    ucret_sozlesmesi_id=contract.id if contract else None,
                    bordro_kalemi_id=line.id if line else None,
                    karar_kullanici_id=creator_id,
                    karar_zamani=source_row.olusturulma_zamani,
                    eslesme_nedeni=(
                        "Ayni ucret artisi kanitindan uretilen sozlesme."
                        if contract
                        else "Tekil ozel odul bordro kalemiyle kaynakli eslesme."
                    ),
                    uuid=match_uuid,
                    olusturan_kullanici_id=creator_id,
                )
            )
            _increment(result, "ucret_bildirimi_eslesmesi")
    target.flush()


def _reconstruct_legacy_payload(target: Session, payroll: BordroKaydi) -> dict[str, object]:
    payload: dict[str, object] = {
        "kazanclar": {},
        "calisma": {},
        "yan_haklar": {},
        "matrah_ve_kesintiler": {},
        "ek_kesintiler": {},
    }
    reverse = {contract.kod: (group, name) for (group, name), contract in KALEM_SOZLUGU.items()}
    lines = target.scalars(
        select(BordroKalemi)
        .where(BordroKalemi.bordro_kaydi_id == payroll.id)
        .order_by(BordroKalemi.sira_no)
    )
    for line in lines:
        group, name = reverse[line.kalem_kodu]
        value = line.tutar if line.deger_turu == "TUTAR" else line.sayisal_deger
        group_payload = payload[group]
        assert isinstance(group_payload, dict)
        group_payload[name] = format(value, ".2f")
    return payload


def hedef_bordro_ozeti(target: Session, yil: int = 2026, ay: int | None = None) -> dict:
    start = date(yil, ay or 1, 1)
    end = (
        date(yil + 1, 1, 1) if ay is None else date(yil + (ay == 12), 1 if ay == 12 else ay + 1, 1)
    )
    rows = target.execute(
        select(BordroKaydi, Kurum.kisa_ad)
        .join(Istihdam, Istihdam.id == BordroKaydi.istihdam_id)
        .join(Kurum, Kurum.id == Istihdam.isveren_kurum_id)
        .where(
            BordroKaydi.donem_tarihi >= start,
            BordroKaydi.donem_tarihi < end,
            BordroKaydi.durum == "ONAYLANDI",
        )
        .order_by(BordroKaydi.donem_tarihi.desc())
    ).all()
    return {
        "yil": yil,
        "toplam_odenen": sum((row.toplam_odenen_tutari for row, _ in rows), Decimal("0")),
        "toplam_kesinti": sum(
            (row.yasal_kesinti_toplam_tutari + row.ek_kesinti_toplam_tutari for row, _ in rows),
            Decimal("0"),
        ),
        "bordrolar": [
            {
                "donem": row.donem_tarihi.strftime("%Y-%m"),
                "isveren": employer,
                "aylik_net_ucret": row.aylik_net_ucret_tutari,
                "aylik_brut_ucret": row.aylik_brut_ucret_tutari,
                "kazanc_toplami": row.kazanc_toplam_tutari,
                "yasal_kesintiler": row.yasal_kesinti_toplam_tutari,
                "ek_kesintiler": row.ek_kesinti_toplam_tutari,
                "toplam_odenen": row.toplam_odenen_tutari,
                "kalemler": _reconstruct_legacy_payload(target, row),
            }
            for row, employer in rows
        ],
    }


def _verify(
    source: Session,
    target: Session,
    mapping: PersonelBordroEslemesi,
    result: PersonelBordroAktarimSonucu,
) -> None:
    _person, _employer, payrolls, notices = _resolve_scope(source, target, mapping)
    models = (
        Personel,
        Istihdam,
        UcretSozlesmesi,
        YanHakTanimi,
        BordroKaydi,
        BordroKalemi,
        BordroYanHak,
        UcretBildirimiKaniti,
        UcretBildirimiEslesmesi,
    )
    expected_counts = {
        "personel": 1,
        "istihdam": 1,
        "ucret_sozlesmesi": sum(row.tur == "UCRET_ARTISI" for row in notices),
        "yan_hak_tanimi": len(
            {
                contract.kod
                for payroll in payrolls
                for group, _name, contract, _value in _legacy_items(payroll)
                if group == "yan_haklar"
            }
        ),
        "bordro_kaydi": len(payrolls),
        "bordro_kalemi": sum(len(_legacy_items(row)) for row in payrolls),
        "bordro_yan_hak": sum(
            group == "yan_haklar"
            for row in payrolls
            for group, _name, _contract, _value in _legacy_items(row)
        ),
        "ucret_bildirimi_kaniti": len(notices),
        "ucret_bildirimi_eslesmesi": len(notices) - result.eslesmeyen_kanit_sayisi,
    }
    for model in models:
        table = model.__tablename__
        count = int(target.scalar(select(func.count()).select_from(model)) or 0)
        result.kaynak_sayilari[table] = expected_counts[table]
        result.hedef_sayilari[table] = count
        if count != expected_counts[table]:
            raise PersonelBordroAktarimHatasi(f"Hedef satir sayisi uyusmuyor: {table}")
        uuids = set(target.scalars(select(model.uuid)).all())
        result.uuid_set_hashleri[table] = _uuid_hash(uuids)

    orphan_queries = (
        "SELECT count(*) FROM personel p LEFT JOIN kisi k ON k.id=p.kisi_id WHERE k.id IS NULL",
        "SELECT count(*) FROM istihdam i LEFT JOIN personel p ON p.id=i.personel_id "
        "LEFT JOIN kurum k ON k.id=i.isveren_kurum_id WHERE p.id IS NULL OR k.id IS NULL",
        "SELECT count(*) FROM bordro_kaydi b LEFT JOIN istihdam i ON i.id=b.istihdam_id "
        "LEFT JOIN kaynak_dosya d ON d.id=b.kaynak_dosya_id WHERE i.id IS NULL OR d.id IS NULL",
        "SELECT count(*) FROM bordro_kalemi k LEFT JOIN bordro_kaydi b "
        "ON b.id=k.bordro_kaydi_id WHERE b.id IS NULL",
        "SELECT count(*) FROM bordro_yan_hak y LEFT JOIN bordro_kaydi b "
        "ON b.id=y.bordro_kaydi_id LEFT JOIN yan_hak_tanimi t "
        "ON t.id=y.yan_hak_tanimi_id WHERE b.id IS NULL OR t.id IS NULL",
    )
    result.yetim_fk_sayisi = sum(
        int(target.execute(text(query)).scalar_one()) for query in orphan_queries
    )
    if result.yetim_fk_sayisi:
        raise PersonelBordroAktarimHatasi("Yetim personel/bordro foreign key bulundu")

    for year in sorted({_period(row.donem).year for row in payrolls}):
        if bordro_ozeti(source, year) != hedef_bordro_ozeti(target, year):
            raise PersonelBordroAktarimHatasi("Bordro golge API mutabakati basarisiz")
    result.api_mutabakati = True


def verify_personnel_payroll(
    source: Session,
    target: Session,
    mapping: PersonelBordroEslemesi,
) -> PersonelBordroAktarimSonucu:
    result = PersonelBordroAktarimSonucu(canonical_islem_degismedi=True)
    _verify(source, target, mapping, result)
    return result


def transfer_personnel_payroll(
    source: Session,
    target: Session,
    mapping: PersonelBordroEslemesi,
    evidence_root: Path,
    *,
    verify: bool = True,
    fail_after: str | None = None,
) -> PersonelBordroAktarimSonucu:
    person, employer, payrolls, notices = _resolve_scope(source, target, mapping)
    hashes = {row.kaynak_sha256 for row in payrolls} | {row.kaynak_sha256 for row in notices}
    files = _find_evidence_files(evidence_root, hashes)
    source_file_uuids = {
        row.sha256: row.uuid
        for row in source.scalars(select(KaynakDosya).where(KaynakDosya.sha256.in_(hashes)))
    }
    result = PersonelBordroAktarimSonucu()
    creator_id = _migration_user_id(target)
    canonical_before = int(target.execute(text("SELECT count(*) FROM islem")).scalar_one())
    _personnel, employment = _ensure_personnel_and_employment(
        target,
        person,
        employer,
        min(_period(row.donem) for row in payrolls),
        creator_id,
        result,
    )
    if fail_after == "istihdam":
        raise PersonelBordroAktarimHatasi("Personel aktarimi hata enjeksiyonunda durduruldu")
    definitions = _ensure_benefit_definitions(target, employment, payrolls, creator_id, result)
    lines = _ensure_payrolls(
        target,
        employment,
        payrolls,
        files,
        evidence_root,
        definitions,
        creator_id,
        result,
        source_file_uuids,
    )
    _ensure_notices(
        target,
        employment,
        notices,
        files,
        evidence_root,
        lines,
        creator_id,
        result,
        source_file_uuids,
    )
    canonical_after = int(target.execute(text("SELECT count(*) FROM islem")).scalar_one())
    result.canonical_islem_degismedi = canonical_before == canonical_after
    if not result.canonical_islem_degismedi:
        raise PersonelBordroAktarimHatasi("Canonical islem sayisi bordro aktariminda degisti")
    if verify:
        inserted = result.eklenen.copy()
        unmatched = result.eslesmeyen_kanit_sayisi
        unchanged = result.canonical_islem_degismedi
        _verify(source, target, mapping, result)
        result.eklenen = inserted
        result.eslesmeyen_kanit_sayisi = unmatched
        result.canonical_islem_degismedi = unchanged
    return result
