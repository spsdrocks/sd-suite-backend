import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Cookie, Depends, HTTPException, Response
from pwdlib import PasswordHash

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"
REFRESH_PATH = "/api/auth"

ACCESS_TTL = timedelta(hours=12)
REFRESH_TTL = timedelta(days=30)

ALGORITHM = "HS256"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain password against a hashed password.

    Args:
        plain_password (str): The plain password to verify.
        hashed_password (str): The hashed password to compare against.

    Returns:
        bool: True if the passwords match, False otherwise.
    """
    hasher = PasswordHash.recommended()

    return hasher.verify(plain_password, hashed_password)


def create_access_token(user_id: int, email: str) -> str:
    """Return a signed JWT identifying the user.
    
    Args:
        user_id (int): The ID of the user.
        email (str): The email of the user.

    Returns:
        str: The signed JWT.
    """
    payload = {
        "sub": str(user_id),
        "email": email,
        "exp": datetime.now(UTC) + ACCESS_TTL,
    }
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=ALGORITHM)


def read_access_token(token: str | None) -> dict | None:
    """Reads and decodes a JWT, returning its claims or None if invalid.
    
    Args:
        token (str | None): The JWT to decode.

    Returns:
        dict | None: The token's claims, or None if the token is missing, invalid or expired.
    """
    if not token:
        return None
    try:
        return jwt.decode(
            token,
            os.environ["JWT_SECRET"],
            algorithms=[ALGORITHM],
            options={"require": ["sub", "email", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None


def create_refresh_token() -> str:
    """Creates a new random refresh token.
    
    Returns:
        str: The new refresh token.
    """
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    """Hash a refresh token.
    
    Only this hash is stored, so a database leak does not expose tokens.
    
    Args:
        token (str): The refresh token to hash.

    Returns:
        str: The hashed refresh token.
    """
    return hashlib.sha256(token.encode()).hexdigest()


def _cookie_options(*, path: str, domain: str | None) -> dict:
    return {
        "path": path,
        "domain": domain,
        "httponly": True,
        "samesite": "lax",
        "secure": os.getenv("COOKIE_SECURE", "true").lower() != "false",
    }


def _access_cookie_options() -> dict:
    # Shared with every subdomain so the gateway can check it.
    return _cookie_options(path="/", domain=os.getenv("COOKIE_DOMAIN") or None)


def _refresh_cookie_options() -> dict:
    # No domain: only ever sent back to the API's auth routes.
    return _cookie_options(path=REFRESH_PATH, domain=None)


def set_access_cookie(response: Response, token: str) -> None:
    """Set the access token cookie on the response.

    Args:
        response (Response): The response object.
        token (str): The access token to set in the cookie.
    """
    response.set_cookie(
        ACCESS_COOKIE,
        token,
        max_age=int(ACCESS_TTL.total_seconds()),
        **_access_cookie_options(),
    )


def set_refresh_cookie(response: Response, token: str) -> None:
    """Set the refresh token cookie on the response.

    Args:
        response (Response): The response object.
        token (str): The refresh token to set in the cookie.
    """
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=int(REFRESH_TTL.total_seconds()),
        **_refresh_cookie_options(),
    )


def clear_auth_cookies(response: Response) -> None:
    """Clear the access and refresh token cookies on the response.
    
    Args:
        response (Response): The response object.
    """
    response.delete_cookie(ACCESS_COOKIE, **_access_cookie_options())
    response.delete_cookie(REFRESH_COOKIE, **_refresh_cookie_options())


def require_user(
    access_token: Annotated[str | None, Cookie()] = None,
) -> dict:
    """Dependency for private routes: the signed-in user's claims, or a 401.
    
    Args:
        access_token (str | None): The access token from the cookie.

    Returns:
        dict: The user's claims.

    Raises:
        HTTPException: If the user is not signed in (401).
    """
    claims = read_access_token(access_token)
    if claims is None:
        raise HTTPException(status_code=401, detail="Not signed in.")
    return claims


CurrentUser = Annotated[dict, Depends(require_user)]
