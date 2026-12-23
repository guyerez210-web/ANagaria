import os
import tempfile

_db = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ.update(DATABASE_URL=f"sqlite:///{_db}", APP_ENV="development", ADMIN_EMAIL="admin@example.com",
                  SUPABASE_URL="https://test-project.supabase.co", SUPABASE_PUBLISHABLE_KEY="sb_publishable_test",
                  AI_RATE_PER_MINUTE="1000")

import time  # noqa: E402
import uuid  # noqa: E402

import jwt  # noqa: E402
import pytest  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import security  # noqa: E402
from app.main import app  # noqa: E402

# A signing key that stands in for the Supabase project's: tokens are signed with it, and the backend
# verifies them against its public half, exactly as it does with the real JWKS.
SIGNING_KEY = ec.generate_private_key(ec.SECP256R1())
ISSUER = "https://test-project.supabase.co/auth/v1"


class _FakeJWKS:
    def get_signing_key_from_jwt(self, token):
        if jwt.get_unverified_header(token).get("kid") != "test-key":
            raise jwt.PyJWKClientError("unknown key")
        return type("Key", (), {"key": SIGNING_KEY.public_key()})()


security._jwks = _FakeJWKS()


def make_token(email: str, sub: str | None = None, key=None, kid: str = "test-key", alg: str = "ES256", **claims) -> str:
    now = int(time.time())
    payload = {"sub": sub or str(uuid.uuid4()), "email": email, "aud": "authenticated", "iss": ISSUER,
               "role": "authenticated", "iat": now, "exp": now + 3600, "is_anonymous": False,
               "user_metadata": {"name": "בדיקה", "phone": "050-0000000"}, **claims}
    return jwt.encode(payload, key or SIGNING_KEY, algorithm=alg, headers={"kid": kid})


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def admin_headers(client):
    return auth(make_token("admin@example.com", sub="00000000-0000-0000-0000-00000000a0a0"))


_n = iter(range(10_000))


@pytest.fixture
def customer(client):
    return auth(make_token(f"c{next(_n)}@example.com"))
