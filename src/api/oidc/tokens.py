"""Keys and signed tokens for the OpenID Connect provider.

Both keys are derived from JWT_SECRET, so every API worker agrees on them
without another secret to manage.
"""

import base64
import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

KEY_ID = "suite-oidc"


def _derive(purpose: str) -> bytes:
    secret = os.environ["JWT_SECRET"].encode()
    return hmac.new(secret, purpose.encode(), hashlib.sha256).digest()


def _private_key() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(_derive("oidc-id-token"))


def public_jwk() -> dict:
    """Return the public key that verifies ID tokens."""
    raw = (
        _private_key()
        .public_key()
        .public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    )
    return {
        "kty": "OKP",
        "crv": "Ed25519",
        "x": base64.urlsafe_b64encode(raw).rstrip(b"=").decode(),
        "kid": KEY_ID,
        "use": "sig",
        "alg": "EdDSA",
    }


def sign_id_token(claims: dict, ttl: timedelta) -> str:
    """Return an ID token the client can verify with the public key."""
    now = datetime.now(UTC)
    return jwt.encode(
        {**claims, "iat": now, "exp": now + ttl},
        _private_key(),
        algorithm="EdDSA",
        headers={"kid": KEY_ID},
    )


def sign(kind: str, claims: dict, ttl: timedelta) -> str:
    """Return a code or access token that only this API can read.

    Each kind has its own key, so one can never be used as another, or as the
    suite's login cookie.
    """
    return jwt.encode(
        {**claims, "exp": datetime.now(UTC) + ttl},
        _derive(f"oidc-{kind}"),
        algorithm="HS256",
    )


def read(kind: str, token: str) -> dict | None:
    """Return the claims of a token made by sign(), or None if invalid."""
    try:
        return jwt.decode(
            token,
            _derive(f"oidc-{kind}"),
            algorithms=["HS256"],
            options={"require": ["exp"]},
        )
    except jwt.InvalidTokenError:
        return None
