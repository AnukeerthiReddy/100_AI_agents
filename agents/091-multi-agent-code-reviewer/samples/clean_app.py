"""SYNTHETIC clean sample — the reviewer should approve this with no findings."""
import hashlib
import os
import sqlite3


def get_user(conn: sqlite3.Connection, username: str):
    """Fetch one user by name using a parameterized query."""
    return conn.execute(
        "SELECT * FROM users WHERE name = ?", (username,)
    ).fetchone()


def hash_password(password: str) -> str:
    """Hash a password with SHA-256 (demo only; use argon2 in production)."""
    return hashlib.sha256(password.encode()).hexdigest()


def read_config(path: str) -> str:
    """Read a config file, returning empty string if it is missing."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


def api_key() -> str:
    """Load the API key from the environment, never from source."""
    return os.environ["DEMO_API_KEY"]
