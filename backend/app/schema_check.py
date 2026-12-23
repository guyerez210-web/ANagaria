"""Compare a live database with the SQLAlchemy models (read only).

Used to verify that the Supabase migrations in supabase/migrations build exactly
the schema that backend/app/db.py describes. It never writes to the database.

    python -m app.schema_check                # DATABASE_URL from the environment or backend/.env
    python -m app.schema_check --url <url>    # any other database
"""
import argparse
import os
import sys

from sqlalchemy import MetaData, UniqueConstraint, create_engine, inspect
from sqlalchemy.engine import Engine


def _type(t, dialect) -> str:
    return t.compile(dialect=dialect).upper()


def _model_shape(metadata: MetaData, dialect) -> dict:
    shape = {}
    for table in metadata.sorted_tables:
        uniques = {tuple(c.name for c in con.columns) for con in table.constraints if isinstance(con, UniqueConstraint)}
        uniques |= {(c.name,) for c in table.columns if c.unique}
        uniques |= {tuple(c.name for c in ix.columns) for ix in table.indexes if ix.unique}
        shape[table.name] = {
            "columns": {c.name: (_type(c.type, dialect), bool(c.nullable)) for c in table.columns},
            "pk": tuple(c.name for c in table.primary_key.columns),
            "fks": {(tuple(fk.parent.name for fk in con.elements), con.referred_table.name,
                     tuple(fk.column.name for fk in con.elements)) for con in table.foreign_key_constraints},
            "uniques": uniques,
            "indexes": {tuple(c.name for c in ix.columns) for ix in table.indexes if not ix.unique},
        }
    return shape


def _db_shape(engine: Engine, names, schema: str | None) -> dict:
    insp, shape = inspect(engine), {}
    existing = set(insp.get_table_names(schema=schema))
    for name in names:
        if name not in existing:
            continue
        indexes = insp.get_indexes(name, schema=schema)
        uniques = {tuple(u["column_names"]) for u in insp.get_unique_constraints(name, schema=schema)}
        uniques |= {tuple(ix["column_names"]) for ix in indexes if ix.get("unique")}
        shape[name] = {
            "columns": {c["name"]: (_type(c["type"], engine.dialect), bool(c["nullable"]))
                        for c in insp.get_columns(name, schema=schema)},
            "pk": tuple(insp.get_pk_constraint(name, schema=schema)["constrained_columns"]),
            "fks": {(tuple(fk["constrained_columns"]), fk["referred_table"], tuple(fk["referred_columns"]))
                    for fk in insp.get_foreign_keys(name, schema=schema)},
            "uniques": uniques,
            "indexes": {tuple(ix["column_names"]) for ix in indexes
                        if not ix.get("unique") and not ix.get("duplicates_constraint")},
        }
    return shape


def compare(engine: Engine, metadata: MetaData, schema: str | None = None) -> list[str]:
    """Return human-readable differences between the database and the models; empty means identical."""
    want = _model_shape(metadata, engine.dialect)
    have = _db_shape(engine, want, schema)
    diffs = [f"missing table: {t}" for t in want if t not in have]
    for t, w in want.items():
        h = have.get(t)
        if h is None:
            continue
        for col, spec in w["columns"].items():
            if col not in h["columns"]:
                diffs.append(f"{t}: missing column {col}")
            elif h["columns"][col] != spec:
                diffs.append(f"{t}.{col}: database {h['columns'][col]} != model {spec}")
        diffs += [f"{t}: extra column {c}" for c in h["columns"] if c not in w["columns"]]
        for key in ("pk", "fks", "uniques", "indexes"):
            if h[key] != w[key]:
                diffs.append(f"{t}: {key} differ: database {sorted(h[key]) if key != 'pk' else h[key]}"
                             f" != model {sorted(w[key]) if key != 'pk' else w[key]}")
    return diffs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", help="database URL (default: DATABASE_URL)")
    args = parser.parse_args()
    if not args.url:
        try:
            from dotenv import load_dotenv
            load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
        except ImportError:
            pass
    url = args.url or os.environ.get("DATABASE_URL", "")
    if not url:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2
    if url.startswith(("postgres://", "postgresql://")):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    os.environ.setdefault("DATABASE_URL", "sqlite://")  # app.db builds an engine on import; keep it harmless
    from .db import Base
    engine = create_engine(url)
    try:
        diffs = compare(engine, Base.metadata, "public" if engine.dialect.name == "postgresql" else None)
    finally:
        engine.dispose()
    for d in diffs:
        print(d)
    print(f"{len(Base.metadata.tables)} tables checked, {len(diffs)} differences")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
