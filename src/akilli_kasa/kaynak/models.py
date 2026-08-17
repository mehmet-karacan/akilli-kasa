import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from akilli_kasa.db.base import Base
from akilli_kasa.db.tipler import KIMLIK_TURU


class KaynakIsleme(Base):
    __tablename__ = "kaynak_isleme"
    __table_args__ = (
        CheckConstraint(
            "durum IN ('BEKLIYOR', 'CALISIYOR', 'BASARILI', 'KARANTINA', 'HATALI')",
            name="durum_gecerli",
        ),
        CheckConstraint("deneme_no >= 1", name="deneme_no_pozitif"),
        CheckConstraint("uretilen_kayit_sayisi >= 0", name="uretilen_kayit_sayisi_gecerli"),
        CheckConstraint("eksik_zorunlu_alan_sayisi >= 0", name="eksik_zorunlu_alan_sayisi_gecerli"),
    )

    id: Mapped[int] = mapped_column(KIMLIK_TURU, Identity(always=True), primary_key=True)
    kaynak_dosya_id: Mapped[int] = mapped_column(
        ForeignKey("kaynak_dosya.id", ondelete="CASCADE"), index=True
    )
    aktor_id: Mapped[int] = mapped_column(ForeignKey("aktor.id"), index=True)
    parser_adi: Mapped[str] = mapped_column(String(100))
    parser_surumu: Mapped[str] = mapped_column(String(30))
    is_turu: Mapped[str] = mapped_column(String(40))
    durum: Mapped[str] = mapped_column(String(20))
    baslama_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    bitis_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deneme_no: Mapped[int] = mapped_column(Integer)
    uretilen_kayit_sayisi: Mapped[int] = mapped_column(Integer, default=0)
    eksik_zorunlu_alan_sayisi: Mapped[int] = mapped_column(Integer, default=0)
    hata_kodu: Mapped[str | None] = mapped_column(String(80))
    hata_ozeti: Mapped[str | None] = mapped_column(Text)
    correlation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    olusturulma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
