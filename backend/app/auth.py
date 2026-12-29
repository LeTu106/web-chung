"""Đăng nhập một người dùng: mật khẩu băm bằng scrypt, phiên ký bằng HMAC."""

import hashlib
import hmac
import secrets
import time

SESSION_SECONDS = 14 * 24 * 3600
COOKIE = "phien"


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        salt = bytes.fromhex(stored.split(":")[0])
    except ValueError:
        return False
    return bool(salt) and hmac.compare_digest(hash_password(password, salt), stored)


def _sign(secret: str, payload: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def new_session(secret: str, now: float | None = None) -> str:
    payload = f"{int((now or time.time()) + SESSION_SECONDS)}.{secrets.token_hex(8)}"
    return f"{payload}.{_sign(secret, payload)}"


def valid_session(secret: str, token: str | None, now: float | None = None) -> bool:
    payload, _, sig = (token or "").rpartition(".")
    if not payload or not hmac.compare_digest(_sign(secret, payload), sig):
        return False
    return int(payload.split(".")[0]) > (now or time.time())


class Throttle:
    """Chặn dò mật khẩu: tối đa 5 lần sai trong 5 phút."""

    def __init__(self, limit: int = 5, window: float = 300):
        self.limit, self.window, self.fails = limit, window, []

    def blocked(self) -> bool:
        cutoff = time.monotonic() - self.window
        self.fails = [t for t in self.fails if t > cutoff]
        return len(self.fails) >= self.limit

    def fail(self) -> None:
        self.fails.append(time.monotonic())
