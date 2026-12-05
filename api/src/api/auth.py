"""Validação de tokens de acesso emitidos pelo Keycloak."""

import hashlib
import json
import os
from dataclasses import dataclass
from functools import lru_cache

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

    @property
    def id(self) -> str:
        pair = json.dumps([self.issuer, self.subject], ensure_ascii=False, separators=(",", ":"))
        return "oidc:" + hashlib.sha256(pair.encode("utf-8")).hexdigest()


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
        if claims.get("typ") != "Bearer" or not isinstance(claims["sub"], str) or not claims["sub"].strip():
            raise unauthorized
        return Identity(issuer=issuer, subject=claims["sub"])
    except PyJWKClientConnectionError:
        raise HTTPException(status_code=503, detail="Serviço de autenticação indisponível") from None
    except PyJWTError:
        raise unauthorized from None
