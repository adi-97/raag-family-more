from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AppLink
from app.services.dashboard import register_section

CATALOG = {
    "paytm": ("Paytm", "https://paytm.com/"),
    "phonepe": ("PhonePe", "https://www.phonepe.com/"),
    "gpay": ("Google Pay", "https://pay.google.com/"),
    "amazonpay": ("Amazon Pay", "https://www.amazon.in/amazonpay/home"),
    "airtel": ("Airtel Thanks", "https://www.airtel.in/"),
    "jio": ("MyJio", "https://www.jio.com/"),
    "vi": ("Vi", "https://www.myvi.in/"),
    "act": ("ACT Fibernet", "https://www.actcorp.in/"),
    "practo": ("Practo", "https://www.practo.com/"),
    "apollo": ("Apollo 24|7", "https://www.apollo247.com/"),
    "tata1mg": ("Tata 1mg", "https://www.1mg.com/"),
    "pharmeasy": ("PharmEasy", "https://pharmeasy.in/"),
    "bigbasket": ("BigBasket", "https://www.bigbasket.com/"),
    "blinkit": ("Blinkit", "https://blinkit.com/"),
    "swiggy": ("Swiggy Instamart", "https://www.swiggy.com/instamart"),
}

PURPOSES = {
    "electricity": ("Electricity", ("paytm", "phonepe")),
    "water": ("Water", ("paytm",)),
    "gas": ("Cooking gas", ("paytm", "phonepe")),
    "phone": ("Mobile", ("airtel", "jio", "vi")),
    "internet": ("Internet", ("act", "airtel")),
    "rent": ("Rent", ("phonepe", "gpay")),
    "maintenance": ("Maintenance", ("phonepe",)),
    "insurance": ("Insurance", ("paytm",)),
    "property_tax": ("Property tax", ("paytm",)),
    "doctor": ("Doctor visits", ("practo", "apollo")),
    "medicines": ("Medicines", ("tata1mg", "pharmeasy", "apollo")),
    "groceries": ("Groceries", ("bigbasket", "blinkit", "swiggy")),
    "other": ("Other payments", ("paytm", "gpay")),
}


class AppLinkError(ValueError):
    pass


def _rows(session: Session, family_id: int) -> list[AppLink]:
    return list(session.scalars(select(AppLink).where(AppLink.family_id == family_id).order_by(AppLink.purpose, AppLink.position, AppLink.id)))


def ensure_defaults(session: Session, family_id: int) -> list[AppLink]:
    rows = _rows(session, family_id)
    if rows:
        return rows
    session.add_all(_default_rows(family_id))
    session.flush()
    return _rows(session, family_id)


def link_out(row: AppLink) -> dict:
    return {"id": row.id, "app_key": row.app_key, "label": row.label, "url": row.url}


def _default_rows(family_id: int) -> list[AppLink]:
    return [
        AppLink(family_id=family_id, purpose=purpose, app_key=key, label=CATALOG[key][0], url=CATALOG[key][1], position=position)
        for purpose, (_, keys) in PURPOSES.items()
        for position, key in enumerate(keys)
    ]


def view(session: Session, family_id: int, rows: list[AppLink] | None = None) -> dict:
    rows = rows if rows is not None else (_rows(session, family_id) or _default_rows(family_id))
    return {
        "catalog": [{"key": k, "label": label, "url": url} for k, (label, url) in CATALOG.items()],
        "purposes": [
            {"key": key, "label": label, "apps": [link_out(r) for r in rows if r.purpose == key]}
            for key, (label, _) in PURPOSES.items()
        ],
    }


def _purpose_rows(session: Session, family_id: int, purpose: str) -> list[AppLink]:
    return [r for r in ensure_defaults(session, family_id) if r.purpose == purpose]


def add(session: Session, family_id: int, purpose: str, app_key: str | None, label: str | None, url: str | None) -> AppLink:
    if purpose not in PURPOSES:
        raise AppLinkError("unknown purpose")
    if app_key:
        if app_key not in CATALOG:
            raise AppLinkError("unknown app")
        label, url = CATALOG[app_key]
    elif not (label and url):
        raise AppLinkError("give an app from the list, or a name and a link")
    rows = _purpose_rows(session, family_id, purpose)
    if any((app_key and r.app_key == app_key) or r.url == url for r in rows):
        raise AppLinkError("that app is already on this list")
    row = AppLink(family_id=family_id, purpose=purpose, app_key=app_key, label=label, url=url, position=len(rows))
    session.add(row)
    session.flush()
    return row


def _renumber(rows: list[AppLink]) -> None:
    for position, row in enumerate(rows):
        row.position = position


def move(session: Session, family_id: int, link: AppLink, to: int) -> None:
    rows = _purpose_rows(session, family_id, link.purpose)
    rows.remove(link)
    rows.insert(max(0, min(to, len(rows))), link)
    _renumber(rows)


def remove(session: Session, family_id: int, link: AppLink) -> None:
    rows = _purpose_rows(session, family_id, link.purpose)
    rows.remove(link)
    session.delete(link)
    _renumber(rows)


def section(session: Session, family_id: int, now: datetime) -> dict:
    return view(session, family_id)


def register() -> None:
    register_section("apps", section)
