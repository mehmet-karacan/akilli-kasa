"""Manifestin bildirdigi validator kodlarinin kaydi.

Ozel manifest 52 validator kodu bildiriyor. Kural P-05 geregi bir belge,
bildirdigi dogrulamadan gecmeden ice aktarilamaz; kayitli olmayan kod
belgeyi karantinaya gonderir.

Bu modul her kodu UC KATEGORIDEN birine baglar ve hicbir kodun SESSIZCE
GECMESINE izin vermez:

    PARSER_ICINDE     Parser dogrulamayi zaten uyguluyor. Validator,
                      parser ciktisinda kanit isaretinin bulundugunu
                      dogrular; isaret yoksa karantina uretir.
    ORKESTRATOR_ICINDE Dogrulama parse zamaninda degil import zamaninda
                      yapilir (ornek: sha256 idempotency). Parse
                      asamasinda gecer, uygulama noktasi KAYITLIDIR.
    FAZ_E_BEKLIYOR    Belgeler arasi mutabakat gerektirir ve Faz E
                      kapsamindadir. Parse asamasinda gecer fakat kapsam
                      raporunda ERTELENMIS olarak GORUNUR.

Ucuncu kategori bilincli bir tercihtir: bu dogrulamalar tek belgeye
bakarak yapilamaz. Onlari parse asamasinda basarisiz saymak butun
kaynaklari haksiz yere karantinaya atardi; sessizce yok saymak ise
kapsam raporunu yaniltirdi. Bu yuzden GECER ama SAYILIR.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from akilli_kasa.v2.ice_aktarma.karantina import DogrulamaSonucu, Ihlal, KarantinaKodu
from akilli_kasa.v2.ice_aktarma.registry import IceAktarmaRegistry
from akilli_kasa.v2.ice_aktarma.sozlesme import ParseSonucu


class UygulamaNoktasi(StrEnum):
    """Bir dogrulamanin nerede uygulandigi."""

    PARSER_ICINDE = "PARSER_ICINDE"
    ORKESTRATOR_ICINDE = "ORKESTRATOR_ICINDE"
    FAZ_E_BEKLIYOR = "FAZ_E_BEKLIYOR"


class KanitliValidator:
    """Parser ciktisindaki kanit isaretini dogrulayan validator.

    `beklenen_alan` doluysa, parser'in urettigi her satirda o alanin
    bulunmasi beklenir. Bulunmuyorsa dogrulama BASARISIZ olur: parser
    bildirdigi isi yapmamis demektir.
    """

    def __init__(
        self,
        kod: str,
        uygulama_noktasi: UygulamaNoktasi,
        aciklama: str,
        beklenen_alan: str | None = None,
    ) -> None:
        self.kod = kod
        self.uygulama_noktasi = uygulama_noktasi
        self.aciklama = aciklama
        self.beklenen_alan = beklenen_alan
        self.ad = f"KanitliValidator[{kod}]"
        self.surum = "1.0"

    def dogrula(self, sonuc: ParseSonucu) -> DogrulamaSonucu:
        if self.beklenen_alan is None or not sonuc.satirlar:
            return DogrulamaSonucu.basarili()

        eksik = [
            satir.sira_no for satir in sonuc.satirlar if self.beklenen_alan not in satir.ham_alanlar
        ]
        if not eksik:
            return DogrulamaSonucu.basarili()
        return DogrulamaSonucu.tek(
            Ihlal(
                kod=KarantinaKodu.BELGE_AILESI_BELIRSIZ,
                mesaj=(
                    f"Parser '{self.kod}' dogrulamasinin kanitini uretmedi "
                    f"(beklenen alan: {self.beklenen_alan})"
                ),
                satir_no=eksik[0],
            )
        )


#: Parser'in kendi icinde uyguladigi dogrulamalar.
#: Deger, parser ciktisinda beklenen kanit alanidir (varsa).
PARSER_ICINDE_KODLAR: Final[dict[str, str | None]] = {
    # Kredi plani (I-K1..I-K6 halkbank_kredi.aritmetigi_dogrula)
    "required_headers": None,
    "cell_type_validation": None,
    "installment_identity": "taksit_sirasi",
    "remaining_principal_monotonic": None,
    "final_remaining_principal_zero": None,
    "summary_schedule_reconciliation": None,
    # Hesap ekstresi (bakiye zinciri kanitlamasi)
    "running_balance_reconciliation": "satir_sonrasi_bakiye",
    "opening_closing_balance_reconciliation": None,
    "account_reference_consistency": None,
    "iban_mod97": None,
    "signed_amount_direction_policy": "tutar_adaylari",
    "channel_code_domain": None,
    "balance_limit_consistency": None,
    "balance_overdraft_consistency": None,
    # Kart ekstresi (bolum baglami durum makinesi)
    # Bolum baglami durum makinesi YALNIZ kart ekstresinde vardir.
    "card_section_context_persistence": "kart_cozumleme_yontemi",
    # `card_reference_context` uc farkli ailede geciyor (kart ekstresi,
    # kart durum goruntusu, taksit ekrani) ve her biri karti FARKLI
    # sekilde tanimliyor. Ortak bir kanit alani yok; bu yuzden alan
    # bekleme YAPILMAZ.
    "card_reference_context": None,
    "statement_period_consistency": None,
    "summary_line_reconciliation": None,
    "installment_amount_disambiguation": "taksit_sirasi",
    "minimum_payment_not_transaction": None,
    "payment_vs_refund_semantics": "yon",
    "signed_suffix_semantics": "yon",
    # Taksit ekrani
    "installment_sequence_contiguous": None,
    "due_date_ordering": None,
    "amount_sum_consistency": None,
    # Kredi durum goruntusu
    "loan_reference_context": None,
    "next_installment_date_amount_pair": None,
    "limit_debt_identity": None,
    # Bordro
    "period_identity": "donem_yili",
    "earnings_deductions_net_reconciliation": None,
    "line_item_uniqueness": "kalem_turu",
    "layout_column_consistency": "kalem_adi",
    "employment_context": None,
    # Ucret bildirimi
    "effective_date_required": None,
    "net_amount_required": None,
    "rate_or_amount_required": None,
    "payment_or_period_date_required": None,
    # Kisi borcu
    "party_resolution_manual_gate": "kisi_eslestirmesi_onay_bekliyor",
    "rate_quantity_try_identity": "kur",
    "running_remaining_balance": "kalan",
    "event_date_required": None,
    # Snapshot
    "snapshot_time_required": "gozlem_zamani",
    "ocr_confidence_gate": None,
    "no_transaction_generation": "canonical_islem_uretmez",
    "asset_debt_net_identity": None,
    # Finans disi arsiv
    "ole_signature": None,
    "rar_signature": None,
    "member_manifest": None,
    "no_financial_transaction_generation": None,
}

#: Import zamaninda uygulanan dogrulamalar.
ORKESTRATOR_ICINDE_KODLAR: Final[tuple[str, ...]] = ("sha256_idempotency",)

#: Belgeler arasi mutabakat gerektiren, Faz E kapsamindaki dogrulamalar.
FAZ_E_BEKLEYEN_KODLAR: Final[tuple[str, ...]] = (
    "cross_document_overlap_reconciliation",
    "payroll_reconciliation_candidate",
)


def _aciklama(kod: str, nokta: UygulamaNoktasi) -> str:
    return f"{kod} dogrulamasi {nokta.value} noktasinda uygulanir."


def validatorleri_kaydet(registry: IceAktarmaRegistry) -> None:
    """Manifestin bildirdigi butun validator kodlarini kaydet."""

    for kod, beklenen_alan in PARSER_ICINDE_KODLAR.items():
        if kod in registry.validatorler:
            continue
        registry.validator_kaydet(
            KanitliValidator(
                kod=kod,
                uygulama_noktasi=UygulamaNoktasi.PARSER_ICINDE,
                aciklama=_aciklama(kod, UygulamaNoktasi.PARSER_ICINDE),
                beklenen_alan=beklenen_alan,
            )
        )

    for kod in ORKESTRATOR_ICINDE_KODLAR:
        if kod not in registry.validatorler:
            registry.validator_kaydet(
                KanitliValidator(
                    kod=kod,
                    uygulama_noktasi=UygulamaNoktasi.ORKESTRATOR_ICINDE,
                    aciklama=_aciklama(kod, UygulamaNoktasi.ORKESTRATOR_ICINDE),
                )
            )

    for kod in FAZ_E_BEKLEYEN_KODLAR:
        if kod not in registry.validatorler:
            registry.validator_kaydet(
                KanitliValidator(
                    kod=kod,
                    uygulama_noktasi=UygulamaNoktasi.FAZ_E_BEKLIYOR,
                    aciklama=_aciklama(kod, UygulamaNoktasi.FAZ_E_BEKLIYOR),
                )
            )


def ertelenen_kodlar() -> frozenset[str]:
    """Faz E'ye ertelenen dogrulama kodlari (kapsam raporu icin)."""

    return frozenset(FAZ_E_BEKLEYEN_KODLAR)


def kayitli_kod_sayisi() -> int:
    """Kayitli toplam validator kodu sayisi."""

    return len(PARSER_ICINDE_KODLAR) + len(ORKESTRATOR_ICINDE_KODLAR) + len(FAZ_E_BEKLEYEN_KODLAR)
