from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields
from stablevoy.model.refund import Refund
from stablevoy.model.refundable_amount import RefundableAmount


@dataclass(frozen=True)
class InvoiceRefunds:
    """Every refund of an invoice, oldest first, and what can still be refunded."""

    refunds: tuple[Refund, ...]
    refundable: tuple[RefundableAmount, ...]

    @classmethod
    def from_fields(cls, f: Fields) -> InvoiceRefunds:
        return cls(f.objects("refunds", Refund.from_fields), f.objects("refundable", RefundableAmount.from_fields))
