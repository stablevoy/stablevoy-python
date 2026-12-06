from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields
from stablevoy.model.subscription_period_invoice import SubscriptionPeriodInvoice


@dataclass(frozen=True)
class SubscriptionPeriod:
    """One billing period, with its invoices."""

    index: int
    start: datetime
    end: datetime
    status: str
    """See SubscriptionPeriodStatus."""
    failure_reason: str | None
    """Error code of the last refusal of its invoice, for example networks_unavailable; None when none."""
    failure_message: str | None
    attempts: int
    invoices: tuple[SubscriptionPeriodInvoice, ...]

    @classmethod
    def from_fields(cls, f: Fields) -> SubscriptionPeriod:
        return cls(
            f.integer("index"),
            f.date("start"),
            f.date("end"),
            f.string("status"),
            f.nullable_string("failureReason"),
            f.nullable_string("failureMessage"),
            f.integer("attempts"),
            f.objects("invoices", SubscriptionPeriodInvoice.from_fields),
        )
