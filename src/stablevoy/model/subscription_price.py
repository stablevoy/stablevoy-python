from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class SubscriptionPrice:
    """The price of every period as the shop set it, converted to US cents when each period invoice is made."""

    currency: str
    """ISO 4217 code, or the code of a currency the store added itself."""
    amount: int
    """In the smallest unit: 1999 with exponent 2 is 19.99."""
    exponent: int

    @classmethod
    def from_fields(cls, f: Fields) -> SubscriptionPrice:
        return cls(f.string("currency"), f.integer("amount"), f.integer("exponent"))
