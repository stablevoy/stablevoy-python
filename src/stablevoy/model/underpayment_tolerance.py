from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class UnderpaymentTolerance:
    """
    How much less than the amount due a store accepts on EVM networks (set in the dashboard, read only here). The smaller
    of the two applies; 0 and 0 means an exact payment is needed. Tron invoices always need the exact amount.
    """

    percent_bps: int
    """Share of the amount due, in basis points (100 is 1%)."""
    max_usd_cents: int
    """Ceiling in US cents."""
    cap_percent_bps: int
    """The highest percent_bps the platform allows."""
    cap_usd_cents: int
    """The highest max_usd_cents the platform allows."""

    @classmethod
    def from_fields(cls, f: Fields) -> UnderpaymentTolerance:
        return cls(f.integer("percentBps"), f.integer("maxUsdCents"), f.integer("capPercentBps"), f.integer("capUsdCents"))
