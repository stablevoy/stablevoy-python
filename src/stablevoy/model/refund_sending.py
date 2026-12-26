from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class RefundSending:
    """The last transaction sent for a refund from the dashboard. It may still fail: the refund is paid only once ``transfer`` is set."""

    tx_hash: str
    at: datetime
    explorer_url: str

    @classmethod
    def from_fields(cls, f: Fields) -> RefundSending:
        return cls(f.string("txHash"), f.date("at"), f.string("explorerUrl"))
