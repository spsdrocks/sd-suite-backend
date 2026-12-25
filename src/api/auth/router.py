import os
from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.auth import schemas
from src.api.auth.dependencies import (
    ACCESS_COOKIE,
    REFRESH_TTL,
    CurrentUser,
    clear_auth_cookies,
    create_access_token,
    create_refresh_token,
    hash_refresh_token,
    read_access_token,
    set_access_cookie,
    set_refresh_cookie,
    verify_password,
)
from src.api.auth.rate_limit import (
    clear_login_attempts,
    client_key,
    record_login_attempt,
)
from src.storage.postgres import get_db

router = APIRouter(prefix="/auth", tags=["auth"])

PGConn = Annotated[Session, Depends(get_db)]
RefreshCookie = Annotated[str | None, Cookie()]


@router.post("/login")
def login(
    body: schemas.LoginRequest, request: Request, response: Response, db: PGConn
) -> None:
    """Authenticate a user and set access and refresh cookies.

    Args:
        body (schemas.LoginRequest): The login request data.
        request (Request): The incoming request.
        response (Response): The response object.
        db (PGConn): The database connection.

    Raises:
        HTTPException: If the user is not found or the password is invalid (401),
            or the client has tried too many times (429)."""

    client = client_key(request)
    record_login_attempt(db, client)

    # Get the user by email
    email = body.email.strip().lower()
    user = db.execute(
        text("""
            SELECT id, password_hash FROM users
            WHERE email = :email
        """),
        {"email": email},
    ).first()

    # Handle missing user
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    # Verify password and handle incorrect password
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    # Create and store a new refresh token
    refresh = create_refresh_token()
    db.execute(
        text("""
            INSERT INTO refresh_tokens (token_hash, user_id, expires_at)
            VALUES (:token_hash, :user_id, :expires_at)
        """),
        {
            "token_hash": hash_refresh_token(refresh),
            "user_id": user.id,
            "expires_at": datetime.now(UTC) + REFRESH_TTL,
        },
    )
    clear_login_attempts(db, client)
    db.commit()

    # Set cookies for access and refresh tokens
    set_access_cookie(response, create_access_token(user.id, email))
    set_refresh_cookie(response, refresh)


@router.post("/refresh")
def refresh_token(
    response: Response, db: PGConn, refresh_token: RefreshCookie = None
) -> None:
    """Refresh the access token using a valid refresh token.

    Args:
        response (Response): The response object.
        db (PGConn): The database connection.
        refresh_token (RefreshCookie): The refresh token from the cookie.

    Raises:
        HTTPException: If the refresh token is invalid or expired.
    """

    # Retrieve the user associated with the refresh token if valid
    user = None
    if refresh_token:
        user = db.execute(
            text("""
                SELECT users.id, users.email FROM refresh_tokens
                JOIN users ON users.id = refresh_tokens.user_id
                WHERE refresh_tokens.token_hash = :token_hash
                    AND refresh_tokens.expires_at > CURRENT_TIMESTAMP
            """),
            {"token_hash": hash_refresh_token(refresh_token)},
        ).first()

    # If user not returned, raise an HTTPException for unauthorized access
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in.")

    # Set a new access token cookie
    set_access_cookie(response, create_access_token(user.id, user.email))


@router.post("/logout")
def logout(response: Response, db: PGConn, refresh_token: RefreshCookie = None) -> None:
    """Clear the access and refresh cookies, and delete the refresh token from the database.

    Args:
        response (Response): The response object.
        db (PGConn): The database connection.
        refresh_token (RefreshCookie): The refresh token from the cookie.
    """

    # Delete the refresh token from the database if it exists
    if refresh_token:
        db.execute(
            text("DELETE FROM refresh_tokens WHERE token_hash = :token_hash"),
            {"token_hash": hash_refresh_token(refresh_token)},
        )
        db.commit()

    # Clear the authentication cookies
    clear_auth_cookies(response)


@router.get("/me")
def get_current_user(user: CurrentUser) -> schemas.UserResponse:
    """Return the currently authenticated user's information.

    Args:
        user (CurrentUser): The currently authenticated user.

    Returns:
        schemas.UserResponse: The user's information.
    """
    return schemas.UserResponse(id=int(user["sub"]), email=user["email"])


@router.get("/verify")
def verify_token(request: Request) -> Response:
    """Verify the authenticity of the access token.

    Redirect the user to the Login page if they are not authenticated.

    Args:
        request (Request): The incoming request.

    Returns:
        Response: The response object.
    """

    # If the user has a valid access token return their information
    user = read_access_token(request.cookies.get(ACCESS_COOKIE))
    if user:
        return Response(
            headers={"Remote-User": user["sub"], "Remote-Email": user["email"]}
        )

    # If the user does not have a valid access token, redirect them to the login page if possible.
    headers = request.headers
    auth_url = os.getenv("AUTH_URL")
    host = headers.get("x-forwarded-host")
    if (
        auth_url
        and host
        and headers.get("x-forwarded-method") == "GET"
        and "text/html" in headers.get("accept", "")
    ):
        proto = headers.get("x-forwarded-proto", "https")
        original = f"{proto}://{host}{headers.get('x-forwarded-uri', '/')}"
        query = urlencode({"next": original})
        return RedirectResponse(f"{auth_url}/login?{query}", status_code=302)

    # Return 401 if the user does not have a valid access token and cannot be redirected to the login page.
    return Response(status_code=401)
