from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, UTCDateTime
from app.timeutil import utcnow


class BillCategory(StrEnum):
    ELECTRICITY = "electricity"
    WATER = "water"
    GAS = "gas"
    INTERNET = "internet"
    PHONE = "phone"
    RENT = "rent"
    MAINTENANCE = "maintenance"
    PROPERTY_TAX = "property_tax"
    INSURANCE = "insurance"
    OTHER = "other"


class BillFrequency(StrEnum):
    MONTHLY = "monthly"
    EVERY_2_MONTHS = "every_2_months"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


class Bill(Base):
    __tablename__ = "bills"

    id: Mapped[int] = mapped_column(primary_key=True)
    family_id: Mapped[int] = mapped_column(ForeignKey("families.id", ondelete="CASCADE"), index=True)
    home_member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"))
    payer_id: Mapped[int | None] = mapped_column(ForeignKey("members.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(24))
    provider: Mapped[str | None] = mapped_column(String(120))
    amount_paise: Mapped[int | None] = mapped_column(Integer)
    frequency: Mapped[str] = mapped_column(String(16))
    next_due: Mapped[date] = mapped_column(Date)
    remind_days_before: Mapped[int] = mapped_column(Integer, default=2)
    reminder_id: Mapped[int | None] = mapped_column(ForeignKey("reminders.id", ondelete="SET NULL"))
    pay_app: Mapped[str | None] = mapped_column(String(24))
    pay_url: Mapped[str | None] = mapped_column(String(500))
    last_paid_on: Mapped[date | None] = mapped_column(Date)
    last_paid_paise: Mapped[int | None] = mapped_column(Integer)
    due_day: Mapped[int | None] = mapped_column(Integer)
    prev_due: Mapped[date | None] = mapped_column(Date)
    prev_paid_on: Mapped[date | None] = mapped_column(Date)
    prev_paid_paise: Mapped[int | None] = mapped_column(Integer)
    paid_expense_id: Mapped[int | None] = mapped_column(ForeignKey("expenses.id", ondelete="SET NULL"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
