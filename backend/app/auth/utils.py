"""
Auth utilities: SQLite user store, password hashing, JWT creation/verification.
"""
import hashlib
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import settings

# Constants

ALGORITHM = "HS256"
DB_PATH = Path(__file__).resolve().parent.parent.parent / "users.db"

# Crypto helpers

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer()


def _bcrypt_safe_secret(plain: str) -> str:
    """
    Bcrypt only accepts up to 72 bytes. For longer UTF-8 passwords,
    pre-hash to a fixed-length hex digest before bcrypt.
    """
    if len(plain.encode("utf-8")) <= 72:
        return plain
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()


def hash_password(plain: str) -> str:
    return pwd_context.hash(_bcrypt_safe_secret(plain))


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(_bcrypt_safe_secret(plain), hashed)
    except (ValueError, TypeError):
        return False


# SQLite user store

def init_db() -> None:
    """Create the users table if it does not exist with phone_number support."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            username         TEXT    UNIQUE NOT NULL,
            email            TEXT    UNIQUE NOT NULL,
            hashed_password  TEXT    NOT NULL,
            phone_number     TEXT,
            created_at       TEXT    NOT NULL
        )
    """)
    conn.commit()
    # Handle migration: add phone_number column if it doesn't exist (for existing databases)
    try:
        conn.execute("ALTER TABLE users ADD COLUMN phone_number TEXT")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # Column already exists
    conn.close()


def get_user_by_username(username: str) -> Optional[dict]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_email(email: str) -> Optional[dict]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT * FROM users WHERE email = ?", (email,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def create_user(username: str, email: str, password: str, phone_number: Optional[str] = None) -> dict:
    """Create a new user with optional phone number."""
    hashed = hash_password(password)
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(
        "INSERT INTO users (username, email, hashed_password, phone_number, created_at) VALUES (?, ?, ?, ?, ?)",
        (username, email, hashed, phone_number, now),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return dict(row)


def delete_user(user_id: int, username: str) -> bool:
    """Delete a user account by id + username and return True when deleted."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM users WHERE id = ? AND username = ?",
        (user_id, username),
    )
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


# JWT helpers

def create_access_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {"sub": username, "exp": expire}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=ALGORITHM)


# FastAPI dependency

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """Verify JWT Bearer token and return the authenticated user dict."""
    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET_KEY,
            algorithms=[ALGORITHM],
        )
        username: str = payload.get("sub")
        if not username:
            raise exc
    except JWTError:
        raise exc

    user = get_user_by_username(username)
    if not user:
        raise exc
    return user
