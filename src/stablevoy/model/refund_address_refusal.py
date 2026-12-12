from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class RefundAddressRefusal:
    """The last address the buyer gave was on a sanctions list; the refund still waits for another one."""

    code: str
    at: datetime

    @classmethod
    def from_fields(cls, f: Fields) -> RefundAddressRefusal:
        return cls(f.string("code"), f.date("at"))
