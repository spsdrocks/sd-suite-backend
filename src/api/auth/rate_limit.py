"""Limit how often one client address can try to sign in.

The limit is per address, not per account, so nobody can lock the owner out by
guessing at their email. Counts live in the database, which all API workers share.
"""

from datetime import timedelta
from ipaddress import ip_address, ip_network

from fastapi import HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

MAX_ATTEMPTS = 10
WINDOW = timedelta(minutes=15)


def client_key(request: Request) -> str:
    """Return the address a login attempt is counted against.

    Public traffic arrives through Cloudflare, which sets CF-Connecting-IP to the
    visitor's address and overwrites any value the visitor sent. The connection
    itself always comes from the gateway, so it is only a fallback.

    Args:
        request (Request): The incoming request.

    Returns:
        str: An IPv4 address, or the /64 network of an IPv6 address.
    """
    value = request.headers.get("cf-connecting-ip") or (
        request.client.host if request.client else ""
    )
    try:
        address = ip_address(value)
    except ValueError:
        return "unknown"

    if address.version == 4:
        return str(address)
    if address.ipv4_mapped:
        return str(address.ipv4_mapped)
    # One visitor usually holds a whole /64, so count it as one.
    return str(ip_network((address.packed, 64), strict=False))


def record_login_attempt(db: Session, client: str) -> None:
    """Count a login attempt, refusing it if the client has made too many.

    Call this before checking the password. The count is raised in a single
    statement, so requests sent at the same time cannot all slip under the limit.

    Args:
        db (Session): The database session.
        client (str): The key returned by client_key().

    Raises:
        HTTPException: If the client is over the limit (429).
    """
    db.execute(
        text("""
            DELETE FROM login_attempts
            WHERE window_started_at <= CURRENT_TIMESTAMP - :window
        """),
        {"window": WINDOW},
    )
    db.commit()

    row = db.execute(
        text("""
            INSERT INTO login_attempts (client) VALUES (:client)
            ON CONFLICT (client)
                DO UPDATE SET attempts = login_attempts.attempts + 1
            RETURNING attempts, CEIL(EXTRACT(EPOCH FROM
                window_started_at + :window - CURRENT_TIMESTAMP))::int AS retry_after
        """),
        {"client": client, "window": WINDOW},
    ).one()
    db.commit()

    if row.attempts > MAX_ATTEMPTS:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Try again later.",
            headers={"Retry-After": str(max(row.retry_after, 1))},
        )


def clear_login_attempts(db: Session, client: str) -> None:
    """Forget a client's attempts after it signs in. The caller commits.

    Args:
        db (Session): The database session.
        client (str): The key returned by client_key().
    """
    db.execute(
        text("DELETE FROM login_attempts WHERE client = :client"),
        {"client": client},
    )
