"""Usage metering for a creator storefront."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from typing import Any, Mapping


@dataclass(frozen=True)
class StorefrontEvent:
    customer_id: str
    event_type: str
    units: int
    occurred_on: date


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Mapping[str, Any], status: int) -> None:
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = dict(detail)
        self.status = status


class InfraiAccountClient:
    """Small account client with the response handling used by this example."""

    USAGE_TIMESERIES_CAPABILITY = "account.usage.timeseries"

    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def usage_timeseries(self) -> Mapping[str, Any]:
        path = "/v1/" + self.USAGE_TIMESERIES_CAPABILITY.replace(".", "/")
        request = urllib.request.Request(
            self.base_url + path,
            headers={"Authorization": f"Bearer {self.api_key}"},
            method="GET",
        )
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=15) as response:
                    status = response.status
                    body = response.read().decode("utf-8")
                    headers = response.headers
            except urllib.error.HTTPError as error:
                status = error.code
                body = error.read().decode("utf-8")
                headers = error.headers
            except urllib.error.URLError as error:
                raise RuntimeError(f"Infrai transport error: {error.reason}") from error

            envelope = json.loads(body)
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status >= 500:
                raise RuntimeError(f"Infrai server response: {status}")
            if status == 429 and attempt < 3:
                retry_after = headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 2**attempt
                time.sleep(delay)
                continue
            return envelope["data"]
        raise RuntimeError("Infrai request retry limit reached")


class UsageMeter:
    """Accumulates billable storefront activity by customer and event kind."""

    EVENT_TYPES = frozenset({"asset_delivery", "subscriber_update", "content_processing"})

    def __init__(self) -> None:
        self._totals: dict[tuple[str, str], int] = {}

    def record(self, event: StorefrontEvent) -> None:
        if event.event_type not in self.EVENT_TYPES:
            raise ValueError(f"unsupported event type: {event.event_type}")
        if not event.customer_id or event.units <= 0:
            raise ValueError("customer_id and positive units are required")
        key = (event.customer_id, event.event_type)
        self._totals[key] = self._totals.get(key, 0) + event.units

    def customer_total(self, customer_id: str) -> int:
        return sum(units for (owner, _), units in self._totals.items() if owner == customer_id)

    def invoice_line(self, customer_id: str) -> dict[str, Any]:
        return {
            "customer_id": customer_id,
            "units": self.customer_total(customer_id),
            "breakdown": {
                event_type: self._totals.get((customer_id, event_type), 0)
                for event_type in sorted(self.EVENT_TYPES)
            },
        }


def build_demo_meter() -> UsageMeter:
    meter = UsageMeter()
    for event in (
        StorefrontEvent("shop_42", "asset_delivery", 3, date(2026, 10, 24)),
        StorefrontEvent("shop_42", "subscriber_update", 1, date(2026, 10, 24)),
        StorefrontEvent("shop_42", "content_processing", 2, date(2026, 10, 24)),
    ):
        meter.record(event)
    return meter


def account_usage_snapshot() -> Mapping[str, Any]:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("Set INFRAI_API_KEY before reading the account usage snapshot")
    return InfraiAccountClient(key).usage_timeseries()
