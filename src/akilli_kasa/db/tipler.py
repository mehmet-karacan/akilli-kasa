from sqlalchemy import BigInteger, Integer

KIMLIK_TURU = BigInteger().with_variant(Integer, "sqlite")
