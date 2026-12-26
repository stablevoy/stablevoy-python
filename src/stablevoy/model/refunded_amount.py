from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class RefundedAmount:
    """Completed refunds of an invoice on one network and token."""

    network: str
    token: str
    """Token contract address."""
    amount: str
    """Sum of the completed refunds in the token's base units, as a decimal string."""

    @classmethod
    def from_fields(cls, f: Fields) -> RefundedAmount:
        return cls(f.string("network"), f.string("token"), f.amount("amount"))
