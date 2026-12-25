"""Create a login account. There is no public registration.

Usage: python -m src.scripts.create_user [email]
"""

import sys
from getpass import getpass

from pwdlib import PasswordHash
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.storage.postgres import SessionLocal

MIN_PASSWORD_LENGTH = 8


def create_user(db: Session, email: str, password: str) -> int | None:
    """Return the new user's id, or None if the email is already taken.
    
    Args:
        db: A SQLAlchemy session.
        email: The user's email address.
        password: The user's password.

    Returns:
        The new user's id, or None if the email is already taken.
    """
    user_id = db.execute(
        text("""
            INSERT INTO users (email, password_hash)
            VALUES (:email, :password_hash)
            ON CONFLICT (email) DO NOTHING
            RETURNING id
        """),
        {
            "email": email.strip().lower(),
            "password_hash": PasswordHash.recommended().hash(password),
        },
    ).scalar()
    db.commit()
    return user_id


def main() -> None:
    """Create a new user account."""
    
    email = (sys.argv[1] if len(sys.argv) > 1 else input("Email: ")).strip().lower()
    if "@" not in email:
        sys.exit("Enter a valid email address.")

    password = getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
    if getpass("Repeat password: ") != password:
        sys.exit("Passwords do not match.")

    with SessionLocal() as db:
        user_id = create_user(db, email, password)

    if user_id is None:
        sys.exit(f"An account for {email} already exists.")
    print(f"Created account {user_id} for {email}.")


if __name__ == "__main__":
    main()
