import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SECRET_KEY", "chave-de-teste-com-mais-de-32-caracteres-123456")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from database import Base  # noqa: E402
from app.models.rate_limit import RateLimitAttempt  # noqa: E402
from app.services.rate_limit import RateLimiter  # noqa: E402


class RateLimiterTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine)

    def test_blocks_after_max_attempts_across_sessions(self):
        limiter = RateLimiter("login", max_attempts=3, window_seconds=300)
        with self.Session() as db:
            for _ in range(3):
                self.assertEqual(limiter.seconds_remaining(db, "1.2.3.4"), 0)
                limiter.register_attempt(db, "1.2.3.4")
        with self.Session() as db:  # outra instância/worker, mesmo banco
            self.assertGreater(limiter.seconds_remaining(db, "1.2.3.4"), 0)
            self.assertEqual(limiter.seconds_remaining(db, "5.6.7.8"), 0)

    def test_reset_clears_attempts(self):
        limiter = RateLimiter("login", max_attempts=3, window_seconds=300)
        with self.Session() as db:
            for _ in range(3):
                limiter.register_attempt(db, "1.2.3.4")
            self.assertGreater(limiter.seconds_remaining(db, "1.2.3.4"), 0)
            limiter.reset(db, "1.2.3.4")
            self.assertEqual(limiter.seconds_remaining(db, "1.2.3.4"), 0)

    def test_old_attempts_expire(self):
        limiter = RateLimiter("login", max_attempts=3, window_seconds=300)
        with self.Session() as db:
            antigo = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=301)
            db.add(RateLimitAttempt(kind="login", key="1.2.3.4", attempted_at=antigo))
            db.commit()
            for _ in range(2):
                limiter.register_attempt(db, "1.2.3.4")
            self.assertEqual(limiter.seconds_remaining(db, "1.2.3.4"), 0)


if __name__ == "__main__":
    unittest.main()
