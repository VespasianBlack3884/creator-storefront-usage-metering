from datetime import date

import pytest

from src.usage_metering import StorefrontEvent, UsageMeter


def test_customer_invoice_groups_delivery_updates_and_processing() -> None:
    meter = UsageMeter()
    meter.record(StorefrontEvent("shop_42", "asset_delivery", 3, date(2026, 10, 24)))
    meter.record(StorefrontEvent("shop_42", "subscriber_update", 1, date(2026, 10, 24)))
    meter.record(StorefrontEvent("shop_42", "content_processing", 2, date(2026, 10, 24)))
    meter.record(StorefrontEvent("shop_99", "asset_delivery", 8, date(2026, 10, 24)))

    assert meter.invoice_line("shop_42") == {
        "customer_id": "shop_42",
        "units": 6,
        "breakdown": {
            "asset_delivery": 3,
            "content_processing": 2,
            "subscriber_update": 1,
        },
    }


def test_unknown_event_is_rejected() -> None:
    with pytest.raises(ValueError):
        UsageMeter().record(StorefrontEvent("shop_42", "other", 1, date.today()))
