"""Supabase JWT authentication verification for the Mr-Pong FastAPI service."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import os
from typing import Annotated, Any

from fastapi import Header
import jwt


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified Supabase authenticated principal extracted from a valid Bearer JWT."""

    user_id: str
    email: str | None
    role: str
    raw_claims: dict[str, Any]
    raw_token: str


class JwtAuthError(Exception):
    """Raised when a Bearer JWT is missing, malformed, expired, or fails verification."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def verify_authorization_header(auth_header: str | None) -> str | None:
    """Extract raw Bearer token from an Authorization header, or return None if invalid."""
    if not auth_header or not isinstance(auth_header, str):
        return None
    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return None
    return parts[1].strip()


@lru_cache(maxsize=8)
def _get_jwk_client(jwks_url: str) -> jwt.PyJWKClient:
    """Return a cached PyJWKClient for a Supabase project's JWKS endpoint."""
    return jwt.PyJWKClient(jwks_url)


def verify_supabase_jwt(
    token: str,
    *,
    jwt_secret: str | None = None,
    supabase_url: str | None = None,
    audience: str = "authenticated",
) -> AuthenticatedUser:
    """Verify a Supabase JWT using either HS256 (SUPABASE_JWT_SECRET) or asymmetric JWKS.

    Validates cryptographic signature, expiration (`exp`), audience (`aud`), and
    non-empty subject (`sub`). Raises `JwtAuthError` on any verification failure.
    """
    if not token or not isinstance(token, str) or not token.strip():
        raise JwtAuthError("Missing or invalid Bearer token")

    raw_token = token.strip()
    try:
        header = jwt.get_unverified_header(raw_token)
    except jwt.PyJWTError as exc:
        raise JwtAuthError("Malformed JWT header") from exc

    alg = header.get("alg")
    if not isinstance(alg, str) or not alg:
        raise JwtAuthError("JWT header is missing algorithm (alg)")

    decode_options = {"require": ["exp", "sub", "aud"]}

    try:
        if alg == "HS256":
            resolved_secret = (
                jwt_secret if jwt_secret is not None else os.environ.get("SUPABASE_JWT_SECRET")
            )
            if not resolved_secret or not resolved_secret.strip():
                raise JwtAuthError("Server JWT configuration missing SUPABASE_JWT_SECRET")
            claims = jwt.decode(
                raw_token,
                resolved_secret,
                algorithms=["HS256"],
                audience=audience,
                options=decode_options,
            )
        elif alg in ("RS256", "ES256"):
            resolved_url = (
                supabase_url if supabase_url is not None else os.environ.get("SUPABASE_URL")
            )
            if not resolved_url or not resolved_url.strip():
                raise JwtAuthError(
                    "Server JWT configuration missing SUPABASE_URL for asymmetric JWKS"
                )
            jwks_url = f"{resolved_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
            signing_key = _get_jwk_client(jwks_url).get_signing_key_from_jwt(raw_token)
            claims = jwt.decode(
                raw_token,
                signing_key.key,
                algorithms=["RS256", "ES256"],
                audience=audience,
                options=decode_options,
            )
        else:
            raise JwtAuthError(f"Unsupported JWT algorithm: {alg}")
    except JwtAuthError:
        raise
    except jwt.ExpiredSignatureError as exc:
        raise JwtAuthError("Token has expired") from exc
    except jwt.InvalidAudienceError as exc:
        raise JwtAuthError("Invalid token audience") from exc
    except jwt.PyJWTError as exc:
        raise JwtAuthError("Invalid Bearer token") from exc

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub.strip():
        raise JwtAuthError("Token subject (sub) claim must be a non-empty string")

    email = claims.get("email")
    role = claims.get("role", "authenticated")
    return AuthenticatedUser(
        user_id=sub.strip(),
        email=email if isinstance(email, str) else None,
        role=role if isinstance(role, str) else "authenticated",
        raw_claims=claims,
        raw_token=raw_token,
    )


def require_authenticated_user(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> AuthenticatedUser:
    """FastAPI dependency that extracts and verifies the caller's Supabase Bearer JWT."""
    token = verify_authorization_header(authorization)
    if token is None:
        raise JwtAuthError("Missing or invalid Bearer token")
    return verify_supabase_jwt(token)
