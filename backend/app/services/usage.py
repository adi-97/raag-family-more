from sqlalchemy import insert, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app.models import SarvamUsage


def _bump(connection, day: str) -> int | None:
    return connection.execute(
        update(SarvamUsage).where(SarvamUsage.day == day).values(used=SarvamUsage.used + 1).returning(SarvamUsage.used)
    ).scalar()


def counter(engine: Engine):
    def count(day: str) -> int:
        with engine.begin() as connection:
            used = _bump(connection, day)
        if used is not None:
            return used
        try:
            with engine.begin() as connection:
                connection.execute(insert(SarvamUsage).values(day=day, used=1))
            return 1
        except IntegrityError:
            with engine.begin() as connection:
                return _bump(connection, day) or 1

    return count
