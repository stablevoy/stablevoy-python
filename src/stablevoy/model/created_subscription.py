from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.created_invoice import CreatedInvoice
from stablevoy.model.fields import Fields
from stablevoy.model.subscription import Subscription


@dataclass(frozen=True)
class CreatedSubscription:
    """The answer to creating a subscription."""

    subscription: Subscription
    invoice: CreatedInvoice | None
    """The invoice of the first period, with its checkout_url, when the subscription starts now; None when it starts later."""
    replayed: bool
    """True when the idempotency key matched an earlier request and that subscription is returned."""

    @classmethod
    def from_fields(cls, f: Fields) -> CreatedSubscription:
        invoice = f.nullable_child("invoice")
        return cls(
            Subscription.from_fields(f.child("subscription")),
            None if invoice is None else CreatedInvoice.from_fields(invoice),
            f.boolean("replayed"),
        )
