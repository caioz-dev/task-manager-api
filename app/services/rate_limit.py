import threading
import time


class RateLimiter:
    """Limite de tentativas em memória por chave (ex.: IP do cliente)."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 300):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, list[float]] = {}
        self._blocked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    def seconds_remaining(self, key: str) -> int:
        with self._lock:
            until = self._blocked_until.get(key, 0)
            remaining = until - time.monotonic()
            if remaining <= 0:
                self._blocked_until.pop(key, None)
                return 0
            return int(remaining) + 1

    def register_attempt(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            recent = [t for t in self._attempts.get(key, []) if now - t < self.window_seconds]
            recent.append(now)
            if len(recent) >= self.max_attempts:
                self._blocked_until[key] = now + self.window_seconds
                recent = []
            self._attempts[key] = recent

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)
            self._blocked_until.pop(key, None)


login_limiter = RateLimiter(max_attempts=5, window_seconds=300)
register_limiter = RateLimiter(max_attempts=10, window_seconds=600)
