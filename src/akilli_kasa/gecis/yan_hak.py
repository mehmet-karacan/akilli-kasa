"""Yan hak cuzdan ve hareketlerini PostgreSQL hedefe idempotent aktar."""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from akilli_kasa.domain.models import Islem, YanHakCuzdani, YanHakHareketi
from akilli_kasa.yan_hak.service import yan_hak_ozeti


class YanHakAktarimHatasi(RuntimeError):
    """Yan hak aktarim kapsam veya mutabakat ihlalini bildirir."""


@dataclass
class YanHakAktarimSonucu:
    cuzdan_sayisi: int
    hareket_sayisi: int
    eslesmis_hareket_sayisi: int
    eklenen_cuzdan_sayisi: int = 0
    eklenen_hareket_sayisi: int = 0
    canonical_islem_degismedi: bool = True
    api_mutabakati: bool = False


def _hedef_islem_id(source: Session, target: Session, source_id: int | None) -> int | None:
    if source_id is None:
        return None
    source_transaction = source.get(Islem, source_id)
    if source_transaction is None:
        raise YanHakAktarimHatasi("Yan hak hareketinin kaynak islemi bulunamadi")
    target_id = target.scalar(select(Islem.id).where(Islem.uuid == source_transaction.uuid))
    if target_id is None:
        raise YanHakAktarimHatasi("Yan hak hareketinin hedef canonical islemi bulunamadi")
    return target_id


def verify_benefits(source: Session, target: Session) -> YanHakAktarimSonucu:
    source_wallets = list(source.scalars(select(YanHakCuzdani).order_by(YanHakCuzdani.ad)))
    source_movements = list(
        source.scalars(select(YanHakHareketi).order_by(YanHakHareketi.parmak_izi))
    )
    target_wallets = list(target.scalars(select(YanHakCuzdani).order_by(YanHakCuzdani.ad)))
    target_movements = list(
        target.scalars(select(YanHakHareketi).order_by(YanHakHareketi.parmak_izi))
    )
    if {row.ad for row in source_wallets} != {row.ad for row in target_wallets}:
        raise YanHakAktarimHatasi("Yan hak cuzdan kapsami hedefle uyusmuyor")
    if {row.parmak_izi for row in source_movements} != {row.parmak_izi for row in target_movements}:
        raise YanHakAktarimHatasi("Yan hak hareket kapsami hedefle uyusmuyor")

    def normalize_timestamp(value: datetime | None) -> str | None:
        if value is None:
            return None
        aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return aware.isoformat()

    def normalize_summary(session: Session) -> list[dict]:
        return [
            {
                **row,
                "bakiye_tarihi": normalize_timestamp(row["bakiye_tarihi"]),
                "ilk_hareket": normalize_timestamp(row["ilk_hareket"]),
                "son_hareket": normalize_timestamp(row["son_hareket"]),
            }
            for row in yan_hak_ozeti(session)
        ]

    api_equal = normalize_summary(source) == normalize_summary(target)
    if not api_equal:
        raise YanHakAktarimHatasi("Yan hak golge okuma ozeti kaynakla uyusmuyor")
    return YanHakAktarimSonucu(
        cuzdan_sayisi=len(target_wallets),
        hareket_sayisi=len(target_movements),
        eslesmis_hareket_sayisi=sum(row.eslesen_islem_id is not None for row in target_movements),
        api_mutabakati=True,
    )


def transfer_benefits(
    source: Session,
    target: Session,
    *,
    fail_after: int | None = None,
) -> YanHakAktarimSonucu:
    canonical_before = int(target.scalar(select(func.count()).select_from(Islem)) or 0)
    wallet_map: dict[int, YanHakCuzdani] = {}
    added_wallets = 0
    added_movements = 0

    def checkpoint() -> None:
        if fail_after is not None and added_wallets + added_movements >= fail_after:
            raise YanHakAktarimHatasi("Yan hak aktarimi hata enjeksiyonunda durduruldu")

    for source_wallet in source.scalars(select(YanHakCuzdani).order_by(YanHakCuzdani.id)):
        target_wallet = target.scalar(
            select(YanHakCuzdani).where(YanHakCuzdani.ad == source_wallet.ad)
        )
        if target_wallet is None:
            target_wallet = YanHakCuzdani(
                ad=source_wallet.ad,
                saglayici=source_wallet.saglayici,
                referans_sonu=source_wallet.referans_sonu,
                bakiye=source_wallet.bakiye,
                bakiye_tarihi=source_wallet.bakiye_tarihi,
                aktif=source_wallet.aktif,
                olusturulma_zamani=source_wallet.olusturulma_zamani,
            )
            target.add(target_wallet)
            target.flush()
            added_wallets += 1
            checkpoint()
        else:
            target_wallet.saglayici = source_wallet.saglayici
            target_wallet.referans_sonu = source_wallet.referans_sonu
            target_wallet.bakiye = source_wallet.bakiye
            target_wallet.bakiye_tarihi = source_wallet.bakiye_tarihi
            target_wallet.aktif = source_wallet.aktif
        wallet_map[source_wallet.id] = target_wallet

    for source_movement in source.scalars(select(YanHakHareketi).order_by(YanHakHareketi.id)):
        if target.scalar(
            select(YanHakHareketi.id).where(YanHakHareketi.parmak_izi == source_movement.parmak_izi)
        ):
            continue
        target.add(
            YanHakHareketi(
                cuzdan_id=wallet_map[source_movement.cuzdan_id].id,
                islem_zamani=source_movement.islem_zamani,
                tur=source_movement.tur,
                tutar=source_movement.tutar,
                para_birimi=source_movement.para_birimi,
                isyeri=source_movement.isyeri,
                aciklama=source_movement.aciklama,
                parmak_izi=source_movement.parmak_izi,
                kaynak_sha256=source_movement.kaynak_sha256,
                eslesen_islem_id=_hedef_islem_id(source, target, source_movement.eslesen_islem_id),
                olusturulma_zamani=source_movement.olusturulma_zamani,
            )
        )
        added_movements += 1
        checkpoint()

    target.flush()
    result = verify_benefits(source, target)
    result.eklenen_cuzdan_sayisi = added_wallets
    result.eklenen_hareket_sayisi = added_movements
    result.canonical_islem_degismedi = canonical_before == int(
        target.scalar(select(func.count()).select_from(Islem)) or 0
    )
    if not result.canonical_islem_degismedi:
        raise YanHakAktarimHatasi("Canonical islem sayisi yan hak aktariminda degisti")
    return result
