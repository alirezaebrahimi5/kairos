"""Password hashing + session-token generation.

Hashing
-------
We use ``hashlib.scrypt`` from the standard library instead of adding
``passlib[bcrypt]`` as a dependency: it is vetted, parameterizable, and
keeps the dependency graph small. The stored format is

    scrypt$<N>$<r>$<p>$<salt_hex>$<hash_hex>

so parameters are discoverable and upgradable per-user down the line.

Session tokens
--------------
``secrets.token_urlsafe`` produces 32 bytes of CSPRNG entropy — more
than enough that brute-forcing is not a concern. The raw token is sent
to the client as a cookie; the server persists ``sha256(token)`` in the
``auth_sessions`` table so a database leak alone does not hand attackers
live sessions.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from hashlib import scrypt

from app.domain.auth.entities import MIN_PASSWORD_LENGTH
from app.domain.auth.errors import WeakPasswordError


# Conservative-but-fast defaults (~60ms on a laptop in 2026). Tune if the
# pytest suite gets too slow; the format is self-describing so we can
# upgrade individual users on next login.
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_KEY_LEN = 64
_SCRYPT_SALT_LEN = 16


def hash_password(raw: str) -> str:
    """Validate + hash. Raises ``WeakPasswordError`` when the rules don't hold."""
    if not raw or len(raw) < MIN_PASSWORD_LENGTH:
        raise WeakPasswordError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters.",
            details={"min_length": MIN_PASSWORD_LENGTH},
        )
    salt = secrets.token_bytes(_SCRYPT_SALT_LEN)
    digest = scrypt(
        raw.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_KEY_LEN,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(raw: str, stored: str) -> bool:
    """Constant-time compare against the stored ``scrypt$...`` string."""
    try:
        scheme, n_s, r_s, p_s, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    try:
        n, r, p = int(n_s), int(r_s), int(p_s)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False

    candidate = scrypt(
        (raw or "").encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=len(expected),
    )
    return hmac.compare_digest(candidate, expected)


def generate_session_token() -> str:
    """Return a fresh URL-safe session token (~43 chars)."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """SHA-256 hex digest of ``token``. Used as the stored secret."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
