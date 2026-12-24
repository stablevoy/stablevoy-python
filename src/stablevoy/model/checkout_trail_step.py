from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class CheckoutTrailStep:
    """One step of an invoice on the payment page."""

    step: str
    """See CheckoutStep."""
    at: datetime
    """When the step was first reached."""
    surface: str | None
    """Where the page ran (see CheckoutSurface), only on opened; None otherwise."""
    reason: str | None
    """Why the payment from the wallet failed (see WalletFailureReason), only on wallet_failed; None otherwise or when not reported."""
    network: str | None
    """The key of the network the buyer was paying on, only on wallet_failed and tx_failed; None otherwise or when not reported."""
    connection: str | None
    """How the wallet was connected (see WalletConnection), only on wallet_failed and tx_failed; None otherwise or when not reported."""

    @classmethod
    def from_fields(cls, f: Fields) -> CheckoutTrailStep:
        return cls(
            f.string("step"),
            f.date("at"),
            f.nullable_string("surface"),
            f.nullable_string("reason"),
            f.nullable_string("network"),
            f.nullable_string("connection"),
        )
