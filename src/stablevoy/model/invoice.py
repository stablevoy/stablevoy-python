from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields
from stablevoy.model.invoice_fields import InvoiceFields
from stablevoy.model.invoice_pricing import InvoicePricing
from stablevoy.model.invoice_source import InvoiceSource
from stablevoy.model.refunded_amount import RefundedAmount


@dataclass(frozen=True)
class Invoice(InvoiceFields):
    """An invoice as the API returns it: every field is there, an answer without one is refused with its path."""

    source: InvoiceSource
    """Where the invoice came from; kind "not_recorded" for invoices made before sources were recorded."""
    pricing: InvoicePricing | None
    """
    The price and rate of an invoice created in another currency than USD (amount_usd_cents is that price converted at
    creation, rounded up to the cent). None when priced in USD.
    """
    refunded_amount: tuple[RefundedAmount, ...]
    """Completed refunds per network and token; empty when nothing was refunded."""
    fully_refunded: bool
    """True when completed refunds cover every confirmed payment in full. A refund never changes the invoice status."""
    shortfall_usd_cents: int
    """
    How much less than the amount due a paid invoice was accepted with under the store's underpayment tolerance, in US
    cents rounded up; 0 when it was paid in full or is not paid.
    """

    @classmethod
    def from_fields(cls, f: Fields) -> Invoice:
        return cls(
            *cls._common_values(f),
            source=cls._source(f),
            pricing=cls._pricing(f),
            refunded_amount=cls._refunded_amount(f),
            fully_refunded=f.boolean("fullyRefunded"),
            shortfall_usd_cents=f.integer("shortfallUsdCents"),
        )
