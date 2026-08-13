from fastapi import APIRouter
from pydantic import BaseModel

from akilli_kasa.config import ayarlari_al

router = APIRouter(tags=["saglik"])


class SaglikYaniti(BaseModel):
    durum: str
    uygulama: str
    surum: str


@router.get("/saglik", response_model=SaglikYaniti)
def saglik() -> SaglikYaniti:
    ayarlar = ayarlari_al()
    return SaglikYaniti(durum="saglikli", uygulama=ayarlar.uygulama_adi, surum=ayarlar.surum)
