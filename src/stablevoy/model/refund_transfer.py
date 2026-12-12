from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class RefundTransfer:
    """The transfer that pays a refund, once seen on chain."""

    tx_hash: str
    sender: str
    """The payout wallet the transfer came from (``from`` in the API)."""
    block_number: int
    explorer_url: str

    @classmethod
    def from_fields(cls, f: Fields) -> RefundTransfer:
        return cls(f.string("txHash"), f.string("from"), f.integer("blockNumber"), f.string("explorerUrl"))
