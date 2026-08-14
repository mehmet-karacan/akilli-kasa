from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from akilli_kasa.domain.models import IslemTuru


class IslemGirdisi(BaseModel):
    tur: IslemTuru
    tutar: Decimal = Field(gt=0)
    kaynak_hesap_id: int | None = None
    hedef_hesap_id: int | None = None

    @model_validator(mode="after")
    def hesaplari_dogrula(self) -> "IslemGirdisi":
        if self.tur == IslemTuru.GIDER and self.kaynak_hesap_id is None:
            raise ValueError("GIDER icin kaynak hesap gerekir")
        if self.tur in {IslemTuru.GELIR, IslemTuru.IADE} and self.hedef_hesap_id is None:
            raise ValueError("GELIR veya IADE icin hedef hesap gerekir")
        if self.tur == IslemTuru.TRANSFER and (
            self.kaynak_hesap_id is None
            or self.hedef_hesap_id is None
            or self.kaynak_hesap_id == self.hedef_hesap_id
        ):
            raise ValueError("TRANSFER icin farkli kaynak ve hedef gerekir")
        return self


def kategori_parent_dogrula(
    kategori_id: int, yeni_parent_id: int | None, parent_zinciri: set[int]
) -> None:
    if yeni_parent_id == kategori_id or kategori_id in parent_zinciri:
        raise ValueError("Kategori agacinda dongu olamaz")
