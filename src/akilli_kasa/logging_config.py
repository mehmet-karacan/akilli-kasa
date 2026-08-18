import logging
import re


class HassasVeriFiltresi(logging.Filter):
    """Secret, Access assertion ve tam IBAN degerlerini log satirindan cikartir."""

    _kaliplar = (
        re.compile(r"(?i)(postgresql(?:\+psycopg)?://[^:\s]+:)[^@\s]+(@)"),
        re.compile(r"(?i)\b(password|parola|token|authorization|cookie|cvv)=([^\s&]+)"),
        re.compile(r"(?i)\bTR\d{24}\b"),
    )

    def filter(self, record: logging.LogRecord) -> bool:
        mesaj = record.getMessage()
        mesaj = self._kaliplar[0].sub(r"\1[REDACTED]\2", mesaj)
        mesaj = self._kaliplar[1].sub(r"\1=[REDACTED]", mesaj)
        mesaj = self._kaliplar[2].sub("[REDACTED_IBAN]", mesaj)
        record.msg = mesaj
        record.args = ()
        return True


def logging_ayarla(seviye: str = "INFO") -> None:
    """Hassas payload yazmayan temel uygulama loglamasini kur."""

    logging.basicConfig(
        level=getattr(logging, seviye.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        force=True,
    )
    filtre = HassasVeriFiltresi()
    for handler in logging.getLogger().handlers:
        handler.addFilter(filtre)
