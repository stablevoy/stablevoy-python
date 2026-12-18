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

CommonInvoiceValues = tuple[
    str,
    str,
    str,
    int,
    int,
    str,
    str | None,
    str | None,
    datetime,
    datetime | None,
    str | None,
    datetime,
    tuple[DepositAddress, ...],
    tuple[Payment, ...],
]


@dataclass(frozen=True)
class InvoiceFields:
    """
    The fields every invoice has, in an API answer (Invoice) and in a webhook event (EventInvoice). Amounts are integers
    in US cents.
    """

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

    def is_paid(self) -> bool:
        """True once the order can be fulfilled (paid, overpaid or paid late)."""
        return InvoiceStatus.is_paid(self.status)

    @staticmethod
    def _common_values(f: Fields) -> CommonInvoiceValues:
        return (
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
        )

    @staticmethod
    def _pricing(f: Fields) -> InvoicePricing | None:
        pricing = f.nullable_child("pricing")
        return None if pricing is None else InvoicePricing.from_fields(pricing)

    @staticmethod
    def _source(f: Fields) -> InvoiceSource:
        return InvoiceSource.from_nullable_fields(f.nullable_child("source"))

    @staticmethod
    def _refunded_amount(f: Fields) -> tuple[RefundedAmount, ...]:
        return f.objects("refundedAmount", RefundedAmount.from_fields)
