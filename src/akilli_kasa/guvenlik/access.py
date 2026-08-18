from dataclasses import dataclass
from typing import Any, Protocol

import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWTError


class AccessDogrulamaHatasi(ValueError):
    """Access assertion dogrulanamadiginda hassas ayrinti sizdirmayan hata."""


class ImzaAnahtariCozucu(Protocol):
    def anahtar(self, token: str) -> Any: ...


class JwksImzaAnahtariCozucu:
    def __init__(self, jwks_url: str) -> None:
        self._istemci = PyJWKClient(jwks_url, cache_keys=True, lifespan=300)

    def anahtar(self, token: str) -> Any:
        return self._istemci.get_signing_key_from_jwt(token).key


@dataclass(frozen=True)
class AccessKimligi:
    issuer: str
    subject: str
    audience: str
    e_posta: str | None


class AccessTokenDogrulayici:
    """Cloudflare Access JWT'sini yalniz izinli kriptografik sozlesmeyle acar."""

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_url: str,
        anahtar_cozucu: ImzaAnahtariCozucu | None = None,
    ) -> None:
        self.issuer = issuer.rstrip("/")
        self.audience = audience
        self._anahtar_cozucu = anahtar_cozucu or JwksImzaAnahtariCozucu(jwks_url)

    def dogrula(self, token: str) -> AccessKimligi:
        if not token or token.count(".") != 2:
            raise AccessDogrulamaHatasi("Access oturumu gecersiz")
        try:
            claims = jwt.decode(
                token,
                self._anahtar_cozucu.anahtar(token),
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["iss", "sub", "aud", "iat", "exp"]},
            )
        except (PyJWTError, ValueError, TypeError) as exc:
            raise AccessDogrulamaHatasi("Access oturumu dogrulanamadi") from exc

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject.strip():
            raise AccessDogrulamaHatasi("Access subject alani gecersiz")
        e_posta = claims.get("email")
        return AccessKimligi(
            issuer=self.issuer,
            subject=subject,
            audience=self.audience,
            e_posta=e_posta if isinstance(e_posta, str) else None,
        )
