from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields
from stablevoy.model.invoice_fields import InvoiceFields
from stablevoy.model.invoice_pricing import InvoicePricing
from stablevoy.model.invoice_source import InvoiceSource
from stablevoy.model.refunded_amount import RefundedAmount


@dataclass(frozen=True)
class EventInvoice(InvoiceFields):
    """
    The invoice inside a webhook event. A webhook event is stored when it happens and can be redelivered from the
    dashboard at any time, so an event recorded before a field existed does not carry it: source (before 3 November
    2026), pricing (before 19 November 2026), refunded_amount and fully_refunded (before 13 December 2026),
    shortfall_usd_cents (before the underpayment tolerance). Each of them is None only then, except pricing, which is also
    None for an invoice priced in USD; the rest is as in Invoice.
    """

    source: InvoiceSource | None
    pricing: InvoicePricing | None
    refunded_amount: tuple[RefundedAmount, ...] | None
    fully_refunded: bool | None
    shortfall_usd_cents: int | None

    @classmethod
    def from_fields(cls, f: Fields) -> EventInvoice:
        carried = f.raw()
        return cls(
            *cls._common_values(f),
            source=cls._source(f) if "source" in carried else None,
            pricing=cls._pricing(f) if "pricing" in carried else None,
            refunded_amount=cls._refunded_amount(f) if "refundedAmount" in carried else None,
            fully_refunded=f.boolean("fullyRefunded") if "fullyRefunded" in carried else None,
            shortfall_usd_cents=f.integer("shortfallUsdCents") if "shortfallUsdCents" in carried else None,
        )
