from datetime import datetime

from fastapi import HTTPException

from app.services.check_in import current_month

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
FIRST_YEAR, LAST_YEAR = 2000, 2100


def month_or_422(month: str | None, now: datetime) -> tuple[int, int]:
    if month is None:
        return current_month(now)
    year, number = int(month[:4]), int(month[5:])
    if not FIRST_YEAR <= year <= LAST_YEAR:
        raise HTTPException(422, f"month must be between {FIRST_YEAR}-01 and {LAST_YEAR}-12")
    return year, number
