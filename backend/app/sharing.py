"""View-only share links to a configuration (TASKS.md #10).

A link carries a random token that is not the guest token and grants reading only: the shared view is built
here and never passes through load_config, so the token cannot be used for any change. Each configuration has
at most one active link; making a new one revokes the previous one. Only the token's SHA-256 is stored.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from . import settings
from .db import Configuration, ShareLink, User, now
from .services import can_read, evaluate
from .security import error


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)  # SQLite returns naive UTC datetimes


def _active(db: Session, config_id: str) -> ShareLink | None:
    t = now()
    for link in db.scalars(select(ShareLink).where(ShareLink.config_id == config_id, ShareLink.revoked_at.is_(None))
                           .order_by(ShareLink.id.desc())):
        if _aware(link.expires_at) > t:
            return link
    return None


def can_share(conf: Configuration, user: User | None, guest_token: str | None) -> bool:
    """The owner, or the guest holding the draft's token. An admin who can read every design does not share them."""
    if user is not None and conf.owner_id == user.id:
        return True
    return conf.owner_id is None and can_read(conf, None, guest_token)


def status(db: Session, conf: Configuration) -> dict:
    link = _active(db, conf.id)
    return {"active": link is not None, "expires_at": _aware(link.expires_at).isoformat() if link else None}


def create(db: Session, conf: Configuration, user: User | None) -> dict:
    revoke(db, conf, commit=False)
    token = secrets.token_urlsafe(32)
    expires = now() + timedelta(days=settings.SHARE_LINK_DAYS)
    db.add(ShareLink(config_id=conf.id, token_hash=_hash(token), created_by=user.id if user else None,
                     expires_at=expires))
    db.commit()
    return {"token": token, "expires_at": expires.isoformat()}


def revoke(db: Session, conf: Configuration, commit: bool = True) -> None:
    db.execute(update(ShareLink).where(ShareLink.config_id == conf.id, ShareLink.revoked_at.is_(None))
               .values(revoked_at=now()))
    if commit:
        db.commit()


def shared_view(db: Session, token: str) -> dict:
    """The current version of a shared design, read only. Unknown, revoked and expired links look the same."""
    link = db.scalars(select(ShareLink).where(ShareLink.token_hash == _hash(token))).first() if token else None
    if link is None or link.revoked_at is not None or _aware(link.expires_at) <= now():
        raise error(404, "share_not_found", "הקישור לא פעיל: פג תוקפו או שבוטל")
    conf = db.get(Configuration, link.config_id)
    if conf is None:
        raise error(404, "share_not_found", "הקישור לא פעיל: פג תוקפו או שבוטל")
    sharer = db.get(User, link.created_by) if link.created_by else None
    first_name = (sharer.name.split() or [""])[0][:40] if sharer and sharer.name else None
    ev = evaluate(db, conf.data)
    return {"data": conf.data, "quote": ev["quote"], "shared_by": first_name,
            "expires_at": _aware(link.expires_at).isoformat()}
