import sys
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from app.db import make_engine

SCRIPTS = Path(__file__).resolve().parent / "migrations"
BASELINE = "0001"


def config(connection) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(SCRIPTS))
    cfg.attributes["connection"] = connection
    return cfg


def _adopted_at(connection) -> str:
    from app import models
    from app.db import Base

    current = not compare_metadata(MigrationContext.configure(connection, opts={"compare_type": True}), Base.metadata)
    return "head" if current else BASELINE


def upgrade(engine: Engine, revision: str = "head") -> None:
    with engine.begin() as connection:
        tables = set(inspect(connection).get_table_names())
        if "families" in tables and "alembic_version" not in tables:
            command.stamp(config(connection), _adopted_at(connection))
        command.upgrade(config(connection), revision)


def at_head(engine: Engine) -> bool:
    with engine.connect() as connection:
        current = set(MigrationContext.configure(connection).get_current_heads())
    return current == set(ScriptDirectory.from_config(config(None)).get_heads())


def revise(message: str) -> None:
    engine = make_engine()
    with engine.begin() as connection:
        command.revision(config(connection), message=message, autogenerate=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["revision"]:
        revise(" ".join(sys.argv[2:]) or "change")
    else:
        upgrade(make_engine())
