"""Supabase Auth token verification, the current-user dependencies and a small rate limiter."""
import logging
import ssl
import time
from collections import defaultdict, deque

import certifi
import jwt
from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import settings
from .db import User, get_db

log = logging.getLogger("auth")
ALGORITHMS = ["ES256", "RS256"]  # asymmetric only: a shared-secret (HS256) token is never accepted

_jwks: jwt.PyJWKClient | None = None


def jwks_client() -> jwt.PyJWKClient:
    """Public signing keys of the Supabase project, cached; replaced in tests."""
    global _jwks
    if _jwks is None:
        if not settings.SUPABASE_JWKS_URL:
            raise RuntimeError("SUPABASE_URL is not set")
        # certifi's CA bundle: some Python installs (python.org builds on macOS) ship without system CAs,
        # which would make every key fetch, and so every sign-in, fail.
        tls = ssl.create_default_context(cafile=certifi.where())
        _jwks = jwt.PyJWKClient(settings.SUPABASE_JWKS_URL, cache_keys=True, lifespan=600, timeout=5, ssl_context=tls)
    return _jwks


def verify_token(token: str) -> dict | None:
    """Claims of a valid Supabase access token for a signed-in (non-anonymous) user, else None."""
    try:
        key = jwks_client().get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=ALGORITHMS, audience=settings.SUPABASE_JWT_AUDIENCE,
                            issuer=settings.SUPABASE_JWT_ISSUER, leeway=30,
                            options={"require": ["exp", "iat", "sub", "aud", "iss"]})
    except (jwt.PyJWTError, RuntimeError) as exc:
        log.info("rejected token: %s", type(exc).__name__)
        return None
    if claims.get("role") != "authenticated" or claims.get("is_anonymous") or not claims.get("email"):
        return None
    return claims


def _profile(db: Session, claims: dict) -> User:
    """The users row for this Supabase user, created on first sign-in.

    The role comes only from our database (and ADMIN_EMAIL), never from token metadata the user can edit.
    Linking by email relies on Supabase's email confirmation, so an email in a token is one its owner proved.
    """
    sub, email = claims["sub"], claims["email"].strip().lower()
    user = db.scalars(select(User).where(User.auth_user_id == sub)).first()
    if user is not None:
        return user
    user = db.scalars(select(User).where(User.email == email, User.auth_user_id.is_(None))).first()
    meta = claims.get("user_metadata") or {}
    if user is None:
        user = User(email=email, name=str(meta.get("name") or email.split("@")[0])[:120],
                    phone=str(meta.get("phone") or "")[:40], role="customer")
        db.add(user)
    user.auth_user_id = sub
    if settings.ADMIN_EMAIL and email == settings.ADMIN_EMAIL:
        user.role = "admin"
    try:
        db.commit()
    except IntegrityError:  # a parallel first request created it, or the email belongs to another account
        db.rollback()
        user = db.scalars(select(User).where(User.auth_user_id == sub)).first()
        if user is None:
            raise error(409, "account_conflict", "החשבון הזה כבר מקושר למשתמש אחר. פנו אלינו.")
    return user


def error(status: int, code: str, message: str, **extra) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


def optional_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    claims = verify_token(authorization[7:])
    if claims is None:
        raise error(401, "auth_invalid", "ההתחברות פגה או לא תקינה. התחברו שוב.")
    return _profile(db, claims)


def require_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise error(401, "auth_required", "נדרשת התחברות")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if user.role != "admin":
        raise error(403, "forbidden", "אין הרשאה")
    return user


class RateLimiter:
    # shortcut: in-process memory, per instance; move to a shared store if the backend scales out
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute:
            raise error(429, "rate_limited", "יותר מדי בקשות. נסו שוב בעוד דקה.")
        q.append(now)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    return forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
