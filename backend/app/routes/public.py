"""Auth, catalog and option endpoints."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import services, settings
from ..db import CatalogModel, Material, User, get_db
from ..rules import active_rules
from ..security import error, require_user

router = APIRouter()


class ProfileIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=7, max_length=20, pattern=r"^[0-9+\-\s()]+$")


def user_view(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "phone": user.phone, "role": user.role}


@router.get("/auth/config")
def auth_config():
    """Public Supabase settings for the browser. The publishable key is meant to be public; no secret here."""
    if not settings.SUPABASE_URL or not settings.SUPABASE_PUBLISHABLE_KEY:
        raise error(503, "auth_not_configured", "ההתחברות עדיין לא הוגדרה בשרת")
    return {"supabase_url": settings.SUPABASE_URL, "publishable_key": settings.SUPABASE_PUBLISHABLE_KEY}


@router.get("/auth/me")
def me(user: User = Depends(require_user)):
    return user_view(user)


@router.patch("/auth/me")
def update_me(body: ProfileIn, user: User = Depends(require_user), db: Session = Depends(get_db)):
    user.name, user.phone = body.name.strip(), body.phone.strip()
    db.commit()
    return user_view(user)


def model_view(db: Session, m: CatalogModel) -> dict:
    ev = services.evaluate(db, {**m.template, "model_id": m.id})
    return {"id": m.id, "category": m.category, "title": m.title, "description": m.description,
            "template": m.template, "fixed_price": m.fixed_price, "active": m.active, "price": ev["quote"]}


@router.get("/catalog/models")
def catalog(db: Session = Depends(get_db)):
    models = db.scalars(select(CatalogModel).where(CatalogModel.active.is_(True)).order_by(CatalogModel.sort, CatalogModel.id))
    return [model_view(db, m) for m in models]


@router.get("/catalog/models/{model_id}")
def catalog_model(model_id: int, db: Session = Depends(get_db)):
    m = db.get(CatalogModel, model_id)
    if m is None or not m.active:
        raise error(404, "not_found", "הדגם לא נמצא")
    return model_view(db, m)


@router.get("/catalog/options")
def options(db: Session = Depends(get_db)):
    materials = db.scalars(select(Material).where(Material.active.is_(True)).order_by(Material.sort, Material.code))
    pricing = active_rules(db, "pricing").data
    return {
        "constraints": active_rules(db, "constraints").data,
        "materials": [{"code": m.code, "name": m.name, "color": m.color, "edge": m.edge,
                       "price_pct": pricing.get("material_pct", {}).get(m.code)} for m in materials],
        "currency": pricing.get("currency"),
        "example_prices": bool(pricing.get("example")),
    }
