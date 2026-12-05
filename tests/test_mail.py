"""Tests for mailpiece categorization."""

from datetime import date

from custom_components.cpc_mymail.cpc_api.models import MyMailNotifications
from custom_components.cpc_mymail.mail import MailCategory, build_data

from .conftest import NOTIFICATIONS

TODAY = date(2026, 12, 5)


def test_categorizes_relative_to_today() -> None:
    data = build_data(MyMailNotifications.from_dict(NOTIFICATIONS), TODAY)

    delivered = data.in_category(MailCategory.DELIVERED)
    out = data.in_category(MailCategory.OUT_FOR_DELIVERY)
    soon = data.in_category(MailCategory.ARRIVING_SOON)

    assert [i.mailer_en for i in delivered] == ["City of Example"]
    assert [i.mailer_en for i in out] == ["Example Bank", None]
    assert [(i.mailer_en, i.date) for i in soon] == [
        ("Hydro Example", date(2026, 12, 8))
    ]
    assert out[0].has_ad is True
    assert data.next_delivery == TODAY


def test_arriving_soon_in_the_past_is_delivered() -> None:
    data = build_data(MyMailNotifications.from_dict(NOTIFICATIONS), date(2026, 12, 9))
    assert len(data.in_category(MailCategory.DELIVERED)) == 4
    assert data.next_delivery is None


def test_mailer_language_fallback() -> None:
    data = build_data(MyMailNotifications.from_dict(NOTIFICATIONS), TODAY)
    item = data.items[0]
    assert item.mailer("fr") == "Ville d'Exemple"
    assert item.mailer("en") == "City of Example"
    assert item.mailer("de") == "City of Example"


def test_tolerates_timestamp_dates() -> None:
    raw = {
        "PageNumber": 1,
        "Results": [
            {"Date": "2026-12-06T00:00:00", "Mailpieces": [{"ServiceType": 25}]}
        ],
    }
    data = build_data(MyMailNotifications.from_dict(raw), TODAY)
    assert data.next_delivery == date(2026, 12, 6)
