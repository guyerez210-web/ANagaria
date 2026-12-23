"""Idempotent bootstrap: tables, example rules/materials/catalog, and the admin account from env."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import domain, settings
from .db import Base, CatalogModel, Material, RuleSet, SessionLocal, engine
from .rules import DEFAULTS

log = logging.getLogger("seed")

# Example materials (T05: real textures/colors come from the carpenter).
MATERIALS = [("oak", "אלון טבעי", "#d8ab75", "#a87842", 1), ("walnut", "אגוז", "#7d5236", "#4a2d19", 2),
             ("ash", "אפר בהיר", "#f0e5d2", "#c9b48f", 3), ("white", "לבן מט", "#f8f7f4", "#d6d3cc", 4)]


def _model(category, title, description, width, height, depth, template, material, doors, price, walls=1, mirror=False):
    c = DEFAULTS["constraints"]
    wall = domain.Wall(width=width, cells=tuple(domain.template_cell(template, i) for i in range(domain.cell_count(width, c))))
    cfg = domain.Config(category=category, height=height, depth=depth, walls=(wall,) * walls, material=material,
                        doors=doors, mirror=mirror)
    return CatalogModel(category=category, title=title, description=description,
                        template=domain.dump(domain.normalize(cfg, c)), fixed_price=price)


def catalog() -> list[CatalogModel]:
    return [
        _model("wardrobe", "נורדי 3 דלתות", "ארון ציר משולב: תלייה, מדפים ומגירות.", 1800, 2400, 600, "mixed", "oak", "hinged", 9800),
        _model("wardrobe", "הזזה מראה", "ארון הזזה רחב עם דלת מראה באמצע.", 2400, 2500, 650, "mixed", "white", "sliding", 12900, mirror=True),
        _model("wardrobe", "מדפים פתוחים", "ארון מדפים פתוח, בלי דלתות.", 1200, 2200, 400, "shelves", "ash", "none", 5400),
        _model("wardrobe", "אגוז קלאסי", "ארון ציר מאגוז, בעיקר תלייה.", 2000, 2600, 600, "hang", "walnut", "hinged", 13600),
        _model("walkin", "חדר ארונות L", "שני קירות פתוחים בצורת L.", 2400, 2500, 600, "mixed", "oak", "none", 17900, walls=2),
        _model("walkin", "חדר ארונות U", "שלושה קירות: תלייה, מדפים ומגירות.", 2000, 2500, 600, "mixed", "white", "none", None, walls=3),
    ]


def run(db: Session) -> None:
    for kind, data in DEFAULTS.items():
        if db.scalars(select(RuleSet).where(RuleSet.kind == kind)).first() is None:
            db.add(RuleSet(kind=kind, version=1, data=data))
    if db.scalars(select(Material)).first() is None:
        db.add_all(Material(code=c, name=n, color=col, edge=e, sort=s) for c, n, col, e, s in MATERIALS)
    if db.scalars(select(CatalogModel)).first() is None:
        db.add_all(catalog())
    _ensure_admin(db)
    db.commit()


def _ensure_admin(db: Session) -> None:
    """Admins sign in through Supabase Auth: the account whose confirmed email is ADMIN_EMAIL gets the admin
    role on first sign-in (security._profile). Nothing to create here, and no password is ever stored."""
    if not settings.ADMIN_EMAIL:
        log.warning("ADMIN_EMAIL is not set: no account will get the admin role")


def bootstrap() -> None:
    # shortcut: create_all instead of migrations; switch to Alembic before the first production schema change
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        run(db)
