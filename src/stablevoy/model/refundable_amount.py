from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class RefundableAmount:
    """What can still be refunded on one network and token, in the token's base units, as decimal strings."""

    network: str
    token: str
    """Token contract address."""
    token_decimals: int
    confirmed: str
    """Confirmed payments on this network and token."""
    remaining: str

    @classmethod
    def from_fields(cls, f: Fields) -> RefundableAmount:
        return cls(f.string("network"), f.string("token"), f.integer("tokenDecimals"), f.string("confirmed"), f.string("remaining"))
