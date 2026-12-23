from sqlalchemy import Column, ForeignKey, Integer, MetaData, String, Table, create_engine

from app.db import Base
from app.schema_check import compare


def test_models_match_a_database_built_from_them():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    assert compare(engine, Base.metadata) == []


def test_reports_missing_table_column_and_type_change():
    built = MetaData()
    Table("users", built, Column("id", Integer, primary_key=True), Column("email", String(100), nullable=False))
    engine = create_engine("sqlite://")
    built.create_all(engine)

    model = MetaData()
    Table("users", model, Column("id", Integer, primary_key=True), Column("email", String(200), nullable=False),
          Column("name", String(120), nullable=False))
    Table("orders", model, Column("id", Integer, primary_key=True), Column("user_id", ForeignKey("users.id")))

    diffs = compare(engine, model)
    assert "missing table: orders" in diffs
    assert "users: missing column name" in diffs
    assert any(d.startswith("users.email:") for d in diffs)
