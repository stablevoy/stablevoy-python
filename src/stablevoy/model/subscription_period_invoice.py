from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class SubscriptionPeriodInvoice:
    """An invoice of a period: attempt 1 is the period invoice, attempt 2 the second invoice made when the first went unpaid."""

    id: str
    attempt: int
    status: str
    """See InvoiceStatus."""
    amount_usd_cents: int

    @classmethod
    def from_fields(cls, f: Fields) -> SubscriptionPeriodInvoice:
        return cls(f.string("id"), f.integer("attempt"), f.string("status"), f.integer("amountUsdCents"))
