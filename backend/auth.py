"""User IDs with passwords, sign-in tokens and usage limits."""
import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

TOKEN_HOURS = 12


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(actual.hex(), digest)


class Tokens:
    """Kept in memory, so everyone signs in again after a restart."""

    def __init__(self):
        self._tokens = {}
        self._lock = threading.Lock()

    def create(self, user_id: str) -> str:
        token, now = secrets.token_urlsafe(32), time.time()
        with self._lock:
            self._tokens = {t: v for t, v in self._tokens.items() if v[1] > now}
            self._tokens[token] = (user_id, now + TOKEN_HOURS * 3600)
        return token

    def user(self, token: str):
        user_id, expires = self._tokens.get(token, (None, 0))
        return user_id if expires > time.time() else None

    def remove(self, token: str) -> None:
        with self._lock:
            self._tokens.pop(token, None)


class Limit:
    """Allow a number of actions per time window for each name."""

    def __init__(self, count: int, seconds: int):
        self.count, self.seconds = count, seconds
        self._times = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, name: str) -> bool:
        now = time.time()
        with self._lock:
            if len(self._times) > 5000:
                for key in [k for k, t in self._times.items() if t[-1] < now - self.seconds]:
                    del self._times[key]
            times = self._times[name]
            while times and times[0] < now - self.seconds:
                times.popleft()
            if len(times) >= self.count:
                return False
            times.append(now)
            return True
