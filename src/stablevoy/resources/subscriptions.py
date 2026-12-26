from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import UTC, datetime

from stablevoy.http.transport import Transport
from stablevoy.model.created_subscription import CreatedSubscription
from stablevoy.model.fields import Fields
from stablevoy.model.subscription import Subscription
from stablevoy.model.subscription_detail import SubscriptionDetail
from stablevoy.model.subscription_interval import SubscriptionInterval
from stablevoy.model.subscription_page import SubscriptionPage
from stablevoy.resources.price_body import price_body, whole_positive
from stablevoy.time.utc_day import is_utc_day

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
_IDEMPOTENCY_KEY = re.compile(r"[\x21-\x7e]{1,255}")


class Subscriptions:
    """
    Subscriptions of the store the API key belongs to, billed by invoice: each period the API makes an invoice and sends
    subscription.invoice_created; the shop sends the buyer the payment link (CheckoutLink.for_event). Nothing is charged
    automatically.
    """

    def __init__(self, transport: Transport) -> None:
        self._transport = transport

    def create(
        self,
        amount_usd_cents: int | None = None,
        *,
        interval: str,
        amount: int | None = None,
        currency: str | None = None,
        interval_count: int | None = None,
        starts_at: datetime | None = None,
        ends_after: int | None = None,
        ends_at: datetime | None = None,
        payment_window_minutes: int | None = None,
        external_reference: str | None = None,
        return_url: str | None = None,
        idempotency_key: str | None = None,
    ) -> CreatedSubscription:
        """
        Creates a subscription. The price of each period is amount_usd_cents, or amount in the smallest unit of currency
        (converted when each period invoice is made). interval is one of SubscriptionInterval and interval_count says how
        many make a period. starts_at: a future start, at most a year ahead (a free trial); ends_after (periods) or ends_at
        (a moment), not both. payment_window_minutes: how long each period invoice stays payable, 15 to 10080 and shorter
        than a period. Ranges are checked by the API, which names the field it refused (invalid_interval and the rest).

        When it starts now, the answer carries the first period invoice with its checkout_url; that invoice gets no
        subscription.invoice_created event. Pass your own id as the idempotency key: a retry with the same key and request
        returns the first subscription (replayed: True), and only then does this library retry on its own.
        """
        body = price_body(amount_usd_cents, amount, currency)
        if interval not in SubscriptionInterval.ALL:
            raise ValueError(f"interval must be one of {', '.join(SubscriptionInterval.ALL)}")
        body["interval"] = interval
        if idempotency_key is not None and not _IDEMPOTENCY_KEY.fullmatch(idempotency_key):
            raise ValueError(
                "The idempotency key must be 1 to 255 printable ASCII characters without spaces, such as your customer and plan id"
            )
        if ends_after is not None and ends_at is not None:
            raise ValueError("Give ends_after or ends_at, not both")
        for name, key, value in (
            ("interval_count", "intervalCount", interval_count),
            ("ends_after", "endsAfter", ends_after),
            ("payment_window_minutes", "paymentWindowMinutes", payment_window_minutes),
        ):
            if value is None:
                continue
            if not whole_positive(value):
                raise ValueError(f"{name} must be a positive whole number")
            body[key] = value
        for name, key, moment in (("starts_at", "startsAt", starts_at), ("ends_at", "endsAt", ends_at)):
            if moment is None:
                continue
            # A naive datetime has no zone; guessing one would move the start by hours.
            if not isinstance(moment, datetime) or moment.tzinfo is None:
                raise ValueError(f"{name} must be a datetime with a time zone, such as datetime(2027, 1, 1, tzinfo=UTC)")
            body[key] = moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        if external_reference is not None:
            body["externalReference"] = external_reference
        if return_url is not None:
            body["returnUrl"] = return_url
        return CreatedSubscription.from_fields(Fields.of(self._transport.post("/v1/subscriptions", body, idempotency_key), "subscription"))

    def get(self, subscription_id: str) -> SubscriptionDetail:
        """One subscription with its last 24 periods and their invoices, newest first."""
        _check_id(subscription_id)
        return SubscriptionDetail.from_fields(Fields.of(self._transport.get(f"/v1/subscriptions/{subscription_id}"), "subscription"))

    def list(
        self,
        *,
        limit: int = 50,
        cursor: str | None = None,
        status: str | None = None,
        external_reference: str | None = None,
        created_from: str | None = None,
    ) -> SubscriptionPage:
        """
        One page of subscriptions, newest first. Every filter is optional and they combine: ``status``
        (SubscriptionStatus), ``external_reference`` (exactly) and ``created_from`` (created on or after this UTC day,
        YYYY-MM-DD).
        """
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ValueError("limit must be a whole number from 1 to 100")
        if created_from is not None and not is_utc_day(created_from):
            raise ValueError("created_from must be a date as YYYY-MM-DD")
        # The API counts UTF-16 units, as JavaScript does: a character outside the basic plane (an emoji) is two.
        if external_reference is not None and not 1 <= len(external_reference.encode("utf-16-le")) // 2 <= 200:
            raise ValueError("external_reference must be 1 to 200 characters")
        query: dict[str, str | int] = {"limit": limit}
        if cursor is not None:
            _check_id(cursor, "A cursor is the next_cursor of the previous page")
            query["cursor"] = cursor
        for key, value in (("status", status), ("externalReference", external_reference), ("createdFrom", created_from)):
            if value is not None:
                query[key] = value
        return SubscriptionPage.from_fields(Fields.of(self._transport.get("/v1/subscriptions", query), "subscriptions"))

    def all(
        self,
        *,
        page_size: int = 100,
        status: str | None = None,
        external_reference: str | None = None,
        created_from: str | None = None,
    ) -> Iterator[Subscription]:
        """Every subscription, newest first, fetching the pages as you iterate; the filters are those of ``list()``."""
        cursor: str | None = None
        while True:
            page = self.list(
                limit=page_size, cursor=cursor, status=status, external_reference=external_reference, created_from=created_from
            )
            yield from page.items
            if page.next_cursor is None:
                return
            cursor = page.next_cursor

    def cancel(self, subscription_id: str, *, at_period_end: bool) -> SubscriptionDetail:
        """
        Cancels a subscription. at_period_end True: no further period is made, the current invoice stays payable and the
        subscription becomes cancelled when the period ends. False: cancelled now, with its open invoices. There is no
        default: the choice is yours on every call. A cancelled or ended subscription is refused with
        subscription_not_cancellable.
        """
        _check_id(subscription_id)
        # Checked at run time too: a truthy value such as "no" must not become a choice.
        if not isinstance(at_period_end, bool):
            raise TypeError("at_period_end must be True (cancel when the current period ends) or False (cancel now)")
        body = {"atPeriodEnd": at_period_end}
        return SubscriptionDetail.from_fields(
            Fields.of(self._transport.post(f"/v1/subscriptions/{subscription_id}/cancel", body), "subscription")
        )


def _check_id(value: str, what: str = "A subscription id is a UUID") -> None:
    # Ids are UUIDs; anything else (such as "..") could make the request reach another path with your key.
    if not _UUID.fullmatch(value):
        raise ValueError(f"{what}, like 7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")
