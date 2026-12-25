from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app import models
from app.db import Base, make_engine
from app.migrate import upgrade


def test_migrations_build_exactly_the_models(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'migrated.db'}")
    upgrade(engine)
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection, opts={"compare_type": True}), Base.metadata)
    assert diff == []


def test_a_database_made_before_migrations_is_adopted(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'old.db'}")
    Base.metadata.create_all(engine)
    upgrade(engine)
    assert "alembic_version" in inspect(engine).get_table_names()


def test_a_database_from_the_first_schema_gets_the_later_changes(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'first.db'}")
    upgrade(engine, "0001")
    upgrade(engine)
    assert "low_warned_on" in {c["name"] for c in inspect(engine).get_columns("medicines")}
