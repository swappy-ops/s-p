"""Staff authentication helpers using standard-library HMAC and PBKDF2."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

def _resolve_token_secret() -> str:
    """Prefer SP_TOKEN_SECRET, then a file beside the database so tokens survive
    restarts (a host without env configuration would otherwise log everyone out
    on every boot, invalidating every staff and session mid-shift)."""
    secret = os.environ.get("SP_TOKEN_SECRET")
    if secret:
        return secret
    db_path = os.environ.get(
        "SP_DB_PATH",
        str(os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + os.sep + "sp_v2.db"),
    )
    secret_file = os.path.join(os.path.dirname(os.path.abspath(db_path)), ".sp_token_secret")
    try:
        with open(secret_file, "r", encoding="utf-8") as handle:
            stored = handle.read().strip()
        if stored:
            return stored
    except OSError:
        pass
    generated = secrets.token_urlsafe(48)
    try:
        with open(secret_file, "w", encoding="utf-8") as handle:
            handle.write(generated)
    except OSError:
        pass  # read-only disk: fall back to the ephemeral secret
    return generated


_TOKEN_SECRET = _resolve_token_secret()
_TOKEN_TTL_SECONDS = 8 * 60 * 60
_PIN_ITERATIONS = 310_000
_LOGIN_LIMIT = 8
_LOGIN_WINDOW_SECONDS = 300
_LOGIN_FAILURES: dict[str, deque[float]] = defaultdict(deque)
_LOGIN_LOCK = Lock()


def staff_login_limited(client_key: str) -> bool:
    now = time.monotonic()
    with _LOGIN_LOCK:
        attempts = _LOGIN_FAILURES[client_key]
        while attempts and now - attempts[0] >= _LOGIN_WINDOW_SECONDS:
            attempts.popleft()
        return len(attempts) >= _LOGIN_LIMIT


def record_staff_login_failure(client_key: str) -> None:
    with _LOGIN_LOCK:
        _LOGIN_FAILURES[client_key].append(time.monotonic())


def clear_staff_login_failures(client_key: str) -> None:
    with _LOGIN_LOCK:
        _LOGIN_FAILURES.pop(client_key, None)


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, _PIN_ITERATIONS)
    enc = lambda value: base64.urlsafe_b64encode(value).decode().rstrip("=")
    return f"pbkdf2_sha256${_PIN_ITERATIONS}${enc(salt)}${enc(digest)}"


def verify_pin(pin: str, stored: str | None, stored_hash: str | None) -> tuple[bool, str | None]:
    """Verify a hash or legacy plaintext PIN; return a replacement hash if needed."""
    if stored_hash and stored_hash.startswith("pbkdf2_sha256$"):
        try:
            _, rounds, salt, expected = stored_hash.split("$", 3)
            dec = lambda value: base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
            actual = hashlib.pbkdf2_hmac("sha256", pin.encode(), dec(salt), int(rounds))
            return hmac.compare_digest(actual, dec(expected)), None
        except (ValueError, TypeError):
            return False, None
    if stored is not None and hmac.compare_digest(str(stored), pin):
        return True, hash_pin(pin)
    return False, None


def issue_staff_token(staff: dict) -> str:
    payload = {"sub": staff["id"], "exp": int(time.time()) + _TOKEN_TTL_SECONDS}
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(_TOKEN_SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{signature}"


def verify_staff_token(token: str) -> str | None:
    try:
        raw, supplied = token.rsplit(".", 1)
        expected = hmac.new(_TOKEN_SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, supplied):
            return None
        payload = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        if int(payload["exp"]) < int(time.time()):
            return None
        return str(payload["sub"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
