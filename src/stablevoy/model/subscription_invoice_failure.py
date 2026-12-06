from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class SubscriptionInvoiceFailure:
    """Why a period invoice could not be made (subscription.invoice_failed, and a past_due without an invoice)."""

    reason: str
    """The error code the invoice was refused with, for example networks_unavailable or payout_address_not_set."""
    message: str
    next_attempt_at: datetime
    gives_up_at: datetime
    """After this moment the period counts as unpaid."""

    @classmethod
    def from_fields(cls, f: Fields) -> SubscriptionInvoiceFailure:
        return cls(f.string("reason"), f.string("message"), f.date("nextAttemptAt"), f.date("givesUpAt"))
