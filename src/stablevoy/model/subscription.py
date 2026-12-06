from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields
from stablevoy.model.subscription_price import SubscriptionPrice


@dataclass(frozen=True)
class Subscription:
    """
    A subscription billed by invoice: each period Stablevoy makes an invoice the buyer pays by hand, and the shop sends the
    buyer its payment link. Nothing is charged automatically.
    """

    id: str
    store_id: str
    external_reference: str | None
    price: SubscriptionPrice
    interval: str
    """See SubscriptionInterval."""
    interval_count: int
    payment_window_minutes: int | None
    """Minutes the buyer has to pay each period invoice; None: the store's payment window."""
    starts_at: datetime
    ends_after: int | None
    """Number of periods after which it ends; None: no such end."""
    ends_at: datetime | None
    status: str
    """See SubscriptionStatus."""
    cancel_at_period_end: bool
    """Cancelled at the end of the current period: no further period is made."""
    cancelled_at: datetime | None
    cancel_reason: str | None
    """See SubscriptionCancelReason; None unless cancelled."""
    past_due_since: datetime | None
    past_due_until: datetime | None
    """Until when the past-due period can still be paid; then the subscription is cancelled with payment_failed."""
    ended_at: datetime | None
    next_period_index: int
    next_period_at: datetime | None
    """When the next period invoice is made; None when no further period will be."""
    return_url: str | None
    created_at: datetime

    @classmethod
    def from_fields(cls, f: Fields) -> Subscription:
        return cls(
            f.string("id"),
            f.string("storeId"),
            f.nullable_string("externalReference"),
            SubscriptionPrice.from_fields(f.child("price")),
            f.string("interval"),
            f.integer("intervalCount"),
            f.nullable_integer("paymentWindowMinutes"),
            f.date("startsAt"),
            f.nullable_integer("endsAfter"),
            f.nullable_date("endsAt"),
            f.string("status"),
            f.boolean("cancelAtPeriodEnd"),
            f.nullable_date("cancelledAt"),
            f.nullable_string("cancelReason"),
            f.nullable_date("pastDueSince"),
            f.nullable_date("pastDueUntil"),
            f.nullable_date("endedAt"),
            f.integer("nextPeriodIndex"),
            f.nullable_date("nextPeriodAt"),
            f.nullable_string("returnUrl"),
            f.date("createdAt"),
        )
