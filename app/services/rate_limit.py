from datetime import datetime, timedelta, timezone

from app.models.rate_limit import RateLimitAttempt


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RateLimiter:
    """Limite de tentativas persistido no banco (vale para vários workers)."""

    def __init__(self, kind: str, max_attempts: int = 5, window_seconds: int = 300):
        self.kind = kind
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds

    def _start(self, now: datetime) -> datetime:
        return now - timedelta(seconds=self.window_seconds)

    def _recent(self, db, key: str, now: datetime):
        return (
            db.query(RateLimitAttempt)
            .filter(
                RateLimitAttempt.kind == self.kind,
                RateLimitAttempt.key == key,
                RateLimitAttempt.attempted_at >= self._start(now),
            )
            .order_by(RateLimitAttempt.attempted_at.desc())
            .all()
        )

    def seconds_remaining(self, db, key: str) -> int:
        now = _utcnow()
        recent = self._recent(db, key, now)
        if len(recent) < self.max_attempts:
            return 0
        bloqueado_ate = recent[0].attempted_at + timedelta(seconds=self.window_seconds)
        restante = (bloqueado_ate - now).total_seconds()
        return int(restante) + 1 if restante > 0 else 0

    def register_attempt(self, db, key: str) -> None:
        now = _utcnow()
        db.add(RateLimitAttempt(kind=self.kind, key=key, attempted_at=now))
        db.query(RateLimitAttempt).filter(
            RateLimitAttempt.attempted_at < self._start(now)
        ).delete(synchronize_session=False)
        db.commit()

    def reset(self, db, key: str) -> None:
        db.query(RateLimitAttempt).filter(
            RateLimitAttempt.kind == self.kind,
            RateLimitAttempt.key == key,
        ).delete(synchronize_session=False)
        db.commit()


login_limiter = RateLimiter("login", max_attempts=5, window_seconds=300)
register_limiter = RateLimiter("register", max_attempts=10, window_seconds=600)
