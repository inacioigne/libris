"""Validação de tokens de acesso emitidos pelo Keycloak."""

import hashlib
import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWTError

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Identity:
    issuer: str
    subject: str
    username: str | None = None
    display_name: str | None = None
    email: str | None = None
    picture_url: str | None = None

    @property
    def id(self) -> str:
        pair = json.dumps([self.issuer, self.subject], ensure_ascii=False, separators=(",", ":"))
        return "oidc:" + hashlib.sha256(pair.encode("utf-8")).hexdigest()


def normalize_text(value: object, limit: int | None = None) -> str | None:
    if not isinstance(value, str) or "\x00" in value:
        return None
    value = value.strip()
    if any(0xD800 <= ord(character) <= 0xDFFF for character in value):
        return None
    return value[:limit].rstrip() or None


def normalize_email(value: object) -> str | None:
    email = normalize_text(value)
    if not email or len(email) > 320 or not email.isprintable():
        return None
    local, _, domain = email.rpartition("@")
    # Validação cadastral sem DNS, sem normalizar nem truncar o endereço.
    if not re.fullmatch(r'[^\s@<>()\[\]\\,;:".]+(?:\.[^\s@<>()\[\]\\,;:".]+)*', local):
        return None
    labels = domain.split(".")
    if len(labels) < 2 or not all(
        label and label[0] != "-" and label[-1] != "-"
        and all(character.isalnum() or character == "-" for character in label)
        for label in labels
    ):
        return None
    return email


def normalize_picture_url(value: object) -> str | None:
    url = normalize_text(value)
    if not url or not url.isprintable() or any(char.isspace() or char == "\\" for char in url):
        return None
    try:
        parts = urlsplit(url)
        if parts.scheme in ("http", "https") and parts.hostname and parts.username is None:
            # A leitura de port também valida portas inválidas.
            _ = parts.port
            return url
    except ValueError:
        pass
    return None


@lru_cache(maxsize=1)
def get_jwks_client() -> PyJWKClient:
    issuer = os.getenv("OIDC_ISSUER", "http://localhost:8080/realms/libris")
    url = os.getenv("OIDC_JWKS_URL", f"{issuer}/protocol/openid-connect/certs")
    return PyJWKClient(url, timeout=5, cache_jwk_set=True, lifespan=300)


def authenticated_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    jwks: PyJWKClient = Depends(get_jwks_client),
) -> Identity:
    unauthorized = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                 detail="Credencial ausente ou inválida",
                                 headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        key = jwks.get_signing_key_from_jwt(credentials.credentials)
        issuer = os.getenv("OIDC_ISSUER", "http://localhost:8080/realms/libris")
        claims = jwt.decode(credentials.credentials, key.key, algorithms=["RS256"],
                            issuer=issuer, audience=os.getenv("OIDC_AUDIENCE", "libris-api"),
                            options={"require": ["exp", "iss", "aud", "sub"]})
        if (
            claims.get("typ") != "Bearer"
            or claims["iss"] != issuer
            or not normalize_text(claims["iss"])
            or not normalize_text(claims["sub"])
        ):
            raise unauthorized
        full_name = " ".join(filter(None, (
            normalize_text(claims.get("given_name"), 255),
            normalize_text(claims.get("family_name"), 255),
        )))
        return Identity(
            issuer=claims["iss"],
            subject=claims["sub"],
            username=normalize_text(claims.get("preferred_username"), 255),
            display_name=normalize_text(claims.get("name"), 255) or normalize_text(full_name, 255),
            email=normalize_email(claims.get("email")),
            picture_url=normalize_picture_url(claims.get("picture")),
        )
    except PyJWKClientConnectionError:
        raise HTTPException(status_code=503, detail="Serviço de autenticação indisponível") from None
    except PyJWTError:
        raise unauthorized from None
