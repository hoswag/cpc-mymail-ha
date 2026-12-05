"""Turn raw MyMail notifications into categorized mailpieces."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

from .const import SERVICE_TYPE_ARRIVING_SOON
from .cpc_api.models import Mailpiece, MyMailNotifications
from .cpc_api.types import UNSET


class MailCategory(StrEnum):
    """Delivery status of a mailpiece, as shown in the Canada Post app."""

    OUT_FOR_DELIVERY = "out_for_delivery"
    ARRIVING_SOON = "arriving_soon"
    DELIVERED = "delivered"


@dataclass(frozen=True, slots=True)
class MailItem:
    """A single mailpiece."""

    date: date
    category: MailCategory
    mailer_en: str | None
    mailer_fr: str | None
    has_ad: bool

    def mailer(self, language: str) -> str | None:
        """Mailer name in the given HA language, falling back to the other one."""
        if language.startswith("fr"):
            return self.mailer_fr or self.mailer_en
        return self.mailer_en or self.mailer_fr


@dataclass(frozen=True, slots=True)
class MyMailData:
    """All mailpieces known to MyMail for the account."""

    items: list[MailItem] = field(default_factory=list)

    def in_category(self, category: MailCategory) -> list[MailItem]:
        """Mailpieces with the given status, ordered by date."""
        return [item for item in self.items if item.category is category]

    @property
    def next_delivery(self) -> date | None:
        """Earliest date with mail that has not been delivered yet."""
        return min(
            (i.date for i in self.items if i.category is not MailCategory.DELIVERED),
            default=None,
        )


def build_data(notifications: MyMailNotifications, today: date) -> MyMailData:
    """Categorize every mailpiece relative to ``today``."""
    items = [
        _to_item(piece, delivery_date, today)
        for result in notifications.results
        for delivery_date in [_parse_date(result.date)]
        for piece in result.mailpieces
    ]
    items.sort(key=lambda item: item.date)
    return MyMailData(items)


def _to_item(piece: Mailpiece, delivery_date: date, today: date) -> MailItem:
    if delivery_date < today:
        category = MailCategory.DELIVERED
    elif piece.service_type == SERVICE_TYPE_ARRIVING_SOON:
        category = MailCategory.ARRIVING_SOON
    else:
        category = MailCategory.OUT_FOR_DELIVERY

    name = piece.mailer.name if piece.mailer is not UNSET else None
    return MailItem(
        date=delivery_date,
        category=category,
        mailer_en=name.en if name else None,
        mailer_fr=name.fr if name else None,
        has_ad=piece.has_ad is True,
    )


def _parse_date(value: str) -> date:
    # The spec declares a "full-date" (YYYY-MM-DD); tolerate a trailing time part.
    return date.fromisoformat(value[:10])
