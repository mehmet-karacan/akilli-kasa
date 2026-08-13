import logging


def logging_ayarla(seviye: str = "INFO") -> None:
    """Hassas payload yazmayan temel uygulama loglamasini kur."""

    logging.basicConfig(
        level=getattr(logging, seviye.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
