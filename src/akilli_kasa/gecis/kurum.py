from __future__ import annotations

import hashlib
import re
import unicodedata
import uuid as uuid_lib
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import BorcKalemi, Bordro, Kredi, YanHakCuzdani
from akilli_kasa.kimlik.models import Kullanici
from akilli_kasa.kurum.models import Kurum
from akilli_kasa.normalizasyon import metin_normalize

KURUM_UUID_NAMESPACE = uuid_lib.UUID("04bd7079-aed9-4a48-8572-62b85410356e")
TUR_ONCELIGI = {"BANKA": 0, "ISVEREN": 1, "YAN_HAK_SAGLAYICI": 2}


class KurumAktarimHatasi(RuntimeError):
    """Kurum pilot kapsam veya mutabakat ihlalini bildirir."""


@dataclass(frozen=True)
class KurumAdayi:
    anahtar: str
    kisa_ad: str
    kurum_turu: str
    kurum_kodu: str
    uuid: uuid_lib.UUID


@dataclass
class KurumAktarimSonucu:
    eklenen: int = 0
    kaynak_kurum_sayisi: int = 0
    hedef_eslesen_kurum_sayisi: int = 0
    uuid_set_hashi: str = ""
    yetim_birim_fk_sayisi: int = 0
    cakisan_kod_sayisi: int = 0
    kaynak_tur_sayilari: dict[str, int] = field(default_factory=dict)


def _uuid_hash(values: list[uuid_lib.UUID]) -> str:
    content = "\n".join(sorted(str(value) for value in values)).encode()
    return hashlib.sha256(content).hexdigest()


def _ascii_slug(value: str) -> str:
    translated = value.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))
    ascii_value = unicodedata.normalize("NFKD", translated).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ascii_value).strip("_").upper()
    if not slug:
        raise KurumAktarimHatasi("Kurum kodu uretilemedi")
    return slug


def _kurum_kodu(anahtar: str) -> str:
    slug = _ascii_slug(anahtar)
    base = f"LEGACY_{slug}"
    if len(base) <= 50:
        return base
    digest = hashlib.sha256(anahtar.encode()).hexdigest()[:8].upper()
    return f"{base[:41]}_{digest}"


def _kaynak_adaylari(source: Session) -> list[KurumAdayi]:
    gruplar: dict[str, set[str]] = defaultdict(set)
    kaynaklar = (
        ("ISVEREN", source.scalars(select(Bordro.isveren)).all()),
        ("BANKA", source.scalars(select(Kredi.banka)).all()),
        ("BANKA", source.scalars(select(BorcKalemi.banka)).all()),
        ("YAN_HAK_SAGLAYICI", source.scalars(select(YanHakCuzdani.saglayici)).all()),
    )
    for kurum_turu, names in kaynaklar:
        for name in names:
            if name and (anahtar := metin_normalize(name)):
                gruplar[anahtar].add(kurum_turu)

    gorunen_adlar: dict[str, set[str]] = defaultdict(set)
    for _kurum_turu, names in kaynaklar:
        for name in names:
            if name and (anahtar := metin_normalize(name)):
                gorunen_adlar[anahtar].add(name.strip())

    adaylar: list[KurumAdayi] = []
    kodlar: set[str] = set()
    for anahtar in sorted(gruplar):
        kurum_turu = min(gruplar[anahtar], key=TUR_ONCELIGI.__getitem__)
        kisa_ad = min(
            gorunen_adlar[anahtar],
            key=lambda item: (len(item), item.casefold(), item),
        )
        kurum_kodu = _kurum_kodu(anahtar)
        if kurum_kodu in kodlar:
            raise KurumAktarimHatasi("Kurum kodu cakismasi bulundu")
        kodlar.add(kurum_kodu)
        adaylar.append(
            KurumAdayi(
                anahtar=anahtar,
                kisa_ad=kisa_ad,
                kurum_turu=kurum_turu,
                kurum_kodu=kurum_kodu,
                uuid=uuid_lib.uuid5(KURUM_UUID_NAMESPACE, anahtar),
            )
        )
    return adaylar


def _migration_user_id(target: Session) -> int:
    user_id = target.scalar(
        select(Kullanici.id).where(
            Kullanici.kullanici_adi == "migration", Kullanici.kullanici_turu == "SISTEM"
        )
    )
    if user_id is None:
        raise KurumAktarimHatasi("Hedef migration teknik kullanicisi bulunamadi")
    return int(user_id)


def verify_institutions(source: Session, target: Session) -> KurumAktarimSonucu:
    candidates = _kaynak_adaylari(source)
    expected_uuids = [candidate.uuid for candidate in candidates]
    target_rows = list(target.scalars(select(Kurum).where(Kurum.uuid.in_(expected_uuids))))
    target_by_uuid = {row.uuid: row for row in target_rows}
    for candidate in candidates:
        row = target_by_uuid.get(candidate.uuid)
        if row is None:
            raise KurumAktarimHatasi("Hedef kurum kaydi eksik")
        if (
            row.kurum_kodu,
            row.kurum_turu,
            row.durum,
            row.kisa_ad,
        ) != (
            candidate.kurum_kodu,
            candidate.kurum_turu,
            "AKTIF",
            candidate.kisa_ad,
        ):
            raise KurumAktarimHatasi("Ayni UUID icin kurum verisi farkli")

    duplicate_codes = int(
        target.scalar(
            select(func.count()).select_from(
                select(Kurum.kurum_kodu)
                .group_by(Kurum.kurum_kodu)
                .having(func.count() > 1)
                .subquery()
            )
        )
        or 0
    )
    orphan_units = int(
        target.execute(
            text(
                "SELECT count(*) FROM kurum_birimi kb "
                "LEFT JOIN kurum k ON k.id = kb.kurum_id WHERE k.id IS NULL"
            )
        ).scalar_one()
    )
    type_counts: dict[str, int] = defaultdict(int)
    for candidate in candidates:
        type_counts[candidate.kurum_turu] += 1
    return KurumAktarimSonucu(
        kaynak_kurum_sayisi=len(candidates),
        hedef_eslesen_kurum_sayisi=len(target_rows),
        uuid_set_hashi=_uuid_hash(expected_uuids),
        yetim_birim_fk_sayisi=orphan_units,
        cakisan_kod_sayisi=duplicate_codes,
        kaynak_tur_sayilari=dict(sorted(type_counts.items())),
    )


def transfer_institutions(
    source: Session,
    target: Session,
    *,
    verify: bool = True,
    fail_after: int | None = None,
) -> KurumAktarimSonucu:
    candidates = _kaynak_adaylari(source)
    creator_id = _migration_user_id(target)
    inserted = 0
    for candidate in candidates:
        existing = target.scalar(select(Kurum).where(Kurum.uuid == candidate.uuid))
        if existing is None:
            target.add(
                Kurum(
                    kurum_kodu=candidate.kurum_kodu,
                    kurum_turu=candidate.kurum_turu,
                    durum="AKTIF",
                    hukuki_unvan=None,
                    kisa_ad=candidate.kisa_ad,
                    ulke_kodu=None,
                    swift_bic=None,
                    aciklama=None,
                    uuid=candidate.uuid,
                    olusturan_kullanici_id=creator_id,
                    versiyon_no=1,
                )
            )
            target.flush()
            inserted += 1
            if fail_after is not None and inserted >= fail_after:
                raise KurumAktarimHatasi("Kurum aktarimi hata enjeksiyonunda durduruldu")
    target.flush()
    result = verify_institutions(source, target) if verify else KurumAktarimSonucu()
    result.eklenen = inserted
    return result
