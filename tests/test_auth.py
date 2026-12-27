import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SECRET_KEY", "chave-de-teste-com-mais-de-32-caracteres-123456")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.services.auth import (  # noqa: E402
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ALGORITHM,
    SECRET_KEY,
    create_access_token,
    hash_password,
    verify_password,
    verify_token,
)


class AuthServiceTests(unittest.TestCase):
    def test_create_and_verify_token(self):
        token = create_access_token({"sub": "42"})
        payload = verify_token(token)

        self.assertIsNotNone(payload)
        self.assertEqual(payload["sub"], "42")
        self.assertIn("exp", payload)
        self.assertIsInstance(payload.get("jti"), str)

        header = jwt.get_unverified_header(token)
        self.assertEqual(header["alg"], ALGORITHM)

    def test_token_expires_in_configured_minutes(self):
        token = create_access_token({"sub": "7"})
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"verify_signature": True},
        )
        expected = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        self.assertLess(abs((exp - expected).total_seconds()), 60)

    def test_expired_token_is_rejected(self):
        expired = jwt.encode(
            {
                "sub": "1",
                "exp": datetime.now(timezone.utc) - timedelta(seconds=1),
            },
            SECRET_KEY,
            algorithm=ALGORITHM,
        )
        self.assertIsNone(verify_token(expired))

    def test_token_signed_with_other_key_is_rejected(self):
        forged = jwt.encode(
            {
                "sub": "1",
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            },
            "outra-chave-qualquer-com-tamanho-suficiente-123456",
            algorithm=ALGORITHM,
        )
        self.assertIsNone(verify_token(forged))

    def test_tampered_token_is_rejected(self):
        token = create_access_token({"sub": "1"})
        header, payload, signature = token.split(".")
        tampered = f"{header}.{payload}.{signature[:-2]}xx"
        self.assertIsNone(verify_token(tampered))

    def test_alg_none_token_is_rejected(self):
        unsigned = jwt.encode(
            {
                "sub": "1",
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            },
            key=None,
            algorithm="none",
        )
        self.assertIsNone(verify_token(unsigned))

    def test_malformed_token_is_rejected(self):
        self.assertIsNone(verify_token("isto-nao-e-um-jwt"))

    def test_password_hash_and_verify(self):
        hashed = hash_password("senha-de-teste-123")
        self.assertNotEqual(hashed, "senha-de-teste-123")
        self.assertTrue(verify_password("senha-de-teste-123", hashed))
        self.assertFalse(verify_password("senha-errada", hashed))


if __name__ == "__main__":
    unittest.main()
