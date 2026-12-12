from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields
from stablevoy.model.refund import Refund


@dataclass(frozen=True)
class CreatedRefund:
    """The answer to creating a refund."""

    refund: Refund
    refund_url: str | None
    """
    The page where the buyer gives the address: send it to the buyer. Shown only in this answer; None when you gave the
    address, and on a repeated request with the same idempotency key (get a new one with refunds.new_link()).
    """

    @classmethod
    def from_fields(cls, f: Fields) -> CreatedRefund:
        return cls(Refund.from_fields(f.child("refund")), f.nullable_string("refundUrl"))
