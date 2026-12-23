"""Configuration drafts: create, read, version-checked change, save/claim, and order submission."""
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import services, sharing, workflow
from ..db import Configuration, User, get_db
from ..security import error, optional_user, require_user

router = APIRouter()


class CreateIn(BaseModel):
    category: Literal["wardrobe", "walkin"] | None = None
    model_id: int | None = None


class ChangeIn(BaseModel):
    expected_version: int = Field(ge=1)
    op: str = Field(max_length=40)
    args: dict[str, Any] = Field(default_factory=dict)


@router.post("/configurations")
def create(body: CreateIn, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    conf = services.create_config(db, user, body.category, body.model_id)
    return services.view(db, conf, guest_token=True)


@router.get("/configurations")
def my_designs(user: User = Depends(require_user), db: Session = Depends(get_db)):
    confs = db.scalars(select(Configuration).where(Configuration.owner_id == user.id, Configuration.saved.is_(True))
                       .order_by(Configuration.updated_at.desc()))
    return [{"id": c.id, "version": c.version, "data": c.data, "locked": c.locked,
             "updated_at": c.updated_at.isoformat()} for c in confs]


@router.get("/configurations/{config_id}")
def read(config_id: str, user: User | None = Depends(optional_user), x_guest_token: str | None = Header(default=None),
         db: Session = Depends(get_db)):
    return services.view(db, services.load_config(db, config_id, user, x_guest_token))


@router.patch("/configurations/{config_id}")
def change(config_id: str, body: ChangeIn, user: User | None = Depends(optional_user),
           x_guest_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    conf = services.load_config(db, config_id, user, x_guest_token, write=True)
    source = "admin" if user and user.role == "admin" and conf.owner_id != user.id else "manual"
    conf = services.mutate(db, conf, body.expected_version, body.op, body.args, user, source)
    return services.view(db, conf)


@router.post("/configurations/{config_id}/validate")
def validate(config_id: str, user: User | None = Depends(optional_user),
             x_guest_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    return services.evaluate(db, services.load_config(db, config_id, user, x_guest_token).data)["issues"]


@router.post("/configurations/{config_id}/quote")
def quote(config_id: str, user: User | None = Depends(optional_user),
          x_guest_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    return services.evaluate(db, services.load_config(db, config_id, user, x_guest_token).data)["quote"]


@router.post("/configurations/{config_id}/save")
def save(config_id: str, user: User = Depends(require_user), x_guest_token: str | None = Header(default=None),
         db: Session = Depends(get_db)):
    """Saving requires registration (D13). A guest draft is claimed by the account that saves it."""
    conf = services.load_config(db, config_id, user, x_guest_token)
    if conf.owner_id is None:
        conf.owner_id, conf.guest_token = user.id, None
    conf.saved = True
    db.commit()
    return services.view(db, conf)


@router.post("/configurations/{config_id}/submit")
def submit(config_id: str, user: User = Depends(require_user), x_guest_token: str | None = Header(default=None),
           db: Session = Depends(get_db)):
    conf = services.load_config(db, config_id, user, x_guest_token, write=True)
    if conf.owner_id is None:
        conf.owner_id, conf.guest_token = user.id, None
        db.flush()
    order = workflow.submit(db, user, conf)
    return workflow.order_view(db, order)


def _shareable(db: Session, config_id: str, user: User | None, guest_token: str | None):
    conf = services.load_config(db, config_id, user, guest_token)
    if not sharing.can_share(conf, user, guest_token):
        raise error(403, "forbidden", "רק מי שיצר את העיצוב יכול לשתף אותו")
    return conf


@router.get("/configurations/{config_id}/share")
def share_status(config_id: str, user: User | None = Depends(optional_user),
                 x_guest_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    return sharing.status(db, _shareable(db, config_id, user, x_guest_token))


@router.post("/configurations/{config_id}/share")
def share_create(config_id: str, user: User | None = Depends(optional_user),
                 x_guest_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    """A new view-only link; the previous one of this design stops working."""
    return sharing.create(db, _shareable(db, config_id, user, x_guest_token), user)


@router.delete("/configurations/{config_id}/share")
def share_revoke(config_id: str, user: User | None = Depends(optional_user),
                 x_guest_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    conf = _shareable(db, config_id, user, x_guest_token)
    sharing.revoke(db, conf)
    return sharing.status(db, conf)


@router.get("/shared/{token}")
def shared(token: str, response: Response, db: Session = Depends(get_db)):
    """The shared design for anyone holding the link. No id, owner or guest token in the answer."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return sharing.shared_view(db, token[:100])
