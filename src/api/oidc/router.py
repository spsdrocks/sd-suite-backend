"""A minimal OpenID Connect provider, so AFFiNE signs in with the suite account.

AFFiNE is the only client. The browser visits /oidc/authorize on the public
login site; AFFiNE's server calls the other routes directly at ISSUER.
"""

import base64
import hashlib
import os
import secrets
from datetime import timedelta
from urllib.parse import parse_qs, urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from src.api.auth.dependencies import ACCESS_COOKIE, read_access_token
from src.api.oidc import tokens

router = APIRouter(prefix="/oidc", tags=["oidc"])

# Only reachable inside the Docker network. Must match affine/write-config.js.
ISSUER = "http://api:8000/oidc"
CLIENT_ID = "affine"

CODE_TTL = timedelta(minutes=1)
TOKEN_TTL = timedelta(minutes=5)


def _setting(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise HTTPException(status_code=503, detail=f"{name} is not set.")
    return value.rstrip("/")


def _redirect_uri() -> str:
    return f"{_setting('AFFINE_URL')}/oauth/callback"


def _authorize_url() -> str:
    return f"{_setting('AUTH_URL')}/api/oidc/authorize"


@router.get("/.well-known/openid-configuration")
def discovery() -> dict:
    """Describe the provider to AFFiNE."""
    return {
        "issuer": ISSUER,
        "authorization_endpoint": _authorize_url(),
        "token_endpoint": f"{ISSUER}/token",
        "userinfo_endpoint": f"{ISSUER}/userinfo",
        "jwks_uri": f"{ISSUER}/jwks",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["EdDSA"],
        "token_endpoint_auth_methods_supported": ["client_secret_post"],
        "code_challenge_methods_supported": ["S256"],
        "scopes_supported": ["openid", "email", "profile"],
    }


@router.get("/jwks")
def jwks() -> dict:
    """Return the keys that verify ID tokens."""
    return {"keys": [tokens.public_jwk()]}


@router.get("/authorize")
def authorize(request: Request) -> RedirectResponse:
    """Send a signed-in user back to AFFiNE with a one-minute code.

    A signed-out user goes to the suite login page first, then returns here.

    Raises:
        HTTPException: If the request did not come from AFFiNE's sign-in (400).
    """
    params = request.query_params
    if (
        params.get("client_id") != CLIENT_ID
        or params.get("redirect_uri") != _redirect_uri()
        or params.get("response_type") != "code"
        or params.get("code_challenge_method") != "S256"
        or not params.get("code_challenge")
        or not params.get("state")
    ):
        raise HTTPException(status_code=400, detail="Invalid sign-in request.")

    user = read_access_token(request.cookies.get(ACCESS_COOKIE))
    if user is None:
        back = f"{_authorize_url()}?{request.url.query}"
        query = urlencode({"next": back})
        return RedirectResponse(f"{_setting('AUTH_URL')}/login?{query}", 302)

    code = tokens.sign(
        "code",
        {
            "sub": user["sub"],
            "email": user["email"],
            "nonce": params.get("nonce"),
            "challenge": params["code_challenge"],
        },
        CODE_TTL,
    )
    query = urlencode({"code": code, "state": params["state"]})
    return RedirectResponse(f"{_redirect_uri()}?{query}", 302)


@router.post("/token")
async def token(request: Request) -> dict:
    """Exchange a code for tokens. Called by AFFiNE's server.

    Raises:
        HTTPException: If the client secret (401) or the code (400) is wrong.
    """
    body = parse_qs((await request.body()).decode())
    form = {name: values[0] for name, values in body.items()}

    secret = _setting("AFFINE_OIDC_SECRET")
    if form.get("client_id") != CLIENT_ID or not secrets.compare_digest(
        form.get("client_secret", "").encode(), secret.encode()
    ):
        raise HTTPException(status_code=401, detail="invalid_client")

    claims = tokens.read("code", form.get("code", ""))
    digest = hashlib.sha256(form.get("code_verifier", "").encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    if (
        claims is None
        or form.get("grant_type") != "authorization_code"
        or form.get("redirect_uri") != _redirect_uri()
        or not secrets.compare_digest(challenge, claims["challenge"])
    ):
        raise HTTPException(status_code=400, detail="invalid_grant")

    user = {"sub": claims["sub"], "email": claims["email"]}
    id_claims = {**user, "iss": ISSUER, "aud": CLIENT_ID, "email_verified": True}
    if claims["nonce"]:
        id_claims["nonce"] = claims["nonce"]

    return {
        "access_token": tokens.sign("access", user, TOKEN_TTL),
        "token_type": "Bearer",
        "expires_in": int(TOKEN_TTL.total_seconds()),
        "id_token": tokens.sign_id_token(id_claims, TOKEN_TTL),
    }


@router.get("/userinfo")
def userinfo(request: Request) -> dict:
    """Return who an access token belongs to. Called by AFFiNE's server.

    Raises:
        HTTPException: If the access token is missing or invalid (401).
    """
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    claims = tokens.read("access", value) if scheme.lower() == "bearer" else None
    if claims is None:
        raise HTTPException(status_code=401, detail="invalid_token")

    email = claims["email"]
    return {
        "sub": claims["sub"],
        "email": email,
        "email_verified": True,
        "name": email.split("@")[0],
    }
