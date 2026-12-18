from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.deposit_address import DepositAddress
from stablevoy.model.fields import Fields
from stablevoy.model.invoice_pricing import InvoicePricing
from stablevoy.model.invoice_source import InvoiceSource
from stablevoy.model.invoice_status import InvoiceStatus
from stablevoy.model.payment import Payment
from stablevoy.model.refunded_amount import RefundedAmount


@dataclass(frozen=True)
class Invoice:
    """An invoice as the API returns it. Amounts are integers in US cents."""

    id: str
    store_id: str
    status: str
    amount_usd_cents: int
    fee_bps: int
    invoice_salt: str
    external_reference: str | None
    return_url: str | None
    expires_at: datetime
    paid_at: datetime | None
    hold_reason: str | None
    created_at: datetime
    deposit_addresses: tuple[DepositAddress, ...]
    payments: tuple[Payment, ...]
    source: InvoiceSource | None = None
    """
    Where the invoice came from; None only on invoices from an API older than 31 October 2026 and on webhook events
    recorded before 3 November 2026, which did not carry it.
    """
    pricing: InvoicePricing | None = None
    """
    The price and rate of an invoice created in another currency than USD (amount_usd_cents is that price converted at
    creation, rounded up to the cent). None when priced in USD, and on webhook events recorded before 19 November 2026.
    """
    refunded_amount: tuple[RefundedAmount, ...] | None = None
    """
    Completed refunds per network and token; empty when nothing was refunded. None on invoices and events from before
    13 December 2026, which did not carry it.
    """
    fully_refunded: bool | None = None
    """
    True when completed refunds cover every confirmed payment in full. A refund never changes the invoice status. None
    like refunded_amount.
    """
    shortfall_usd_cents: int | None = None
    """
    How much less than the amount due a paid invoice was accepted with under the store's underpayment tolerance, in US
    cents rounded up; 0 when it was paid in full or is not paid. Always in API answers; None only in webhook events created
    before the underpayment tolerance (a stored event can be redelivered from the dashboard at any time).
    """

    @classmethod
    def from_fields(cls, f: Fields) -> Invoice:
        return cls(
            f.string("id"),
            f.string("storeId"),
            f.string("status"),
            f.integer("amountUsdCents"),
            f.integer("feeBps"),
            f.string("invoiceSalt"),
            f.nullable_string("externalReference"),
            f.nullable_string("returnUrl"),
            f.date("expiresAt"),
            f.nullable_date("paidAt"),
            f.nullable_string("holdReason"),
            f.date("createdAt"),
            f.objects("depositAddresses", DepositAddress.from_fields),
            f.objects("payments", Payment.from_fields),
            InvoiceSource.from_nullable_fields(None if f.raw()["source"] is None else f.child("source")) if "source" in f.raw() else None,
            InvoicePricing.from_fields(f.child("pricing")) if f.raw().get("pricing") is not None else None,
            f.objects("refundedAmount", RefundedAmount.from_fields) if "refundedAmount" in f.raw() else None,
            f.boolean("fullyRefunded") if "fullyRefunded" in f.raw() else None,
            f.integer("shortfallUsdCents") if "shortfallUsdCents" in f.raw() else None,
        )

    def is_paid(self) -> bool:
        """True once the order can be fulfilled (paid, overpaid or paid late)."""
        return InvoiceStatus.is_paid(self.status)
