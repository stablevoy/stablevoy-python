from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields


@dataclass(frozen=True)
class RefundLinkReplacement:
    """The last time the buyer link of a refund was replaced by a new one."""

    at: datetime
    api_key_name: str | None
    """The API key that asked for the new link; None when it was done in the dashboard."""

    @classmethod
    def from_fields(cls, f: Fields) -> RefundLinkReplacement:
        return cls(f.date("at"), f.nullable_string("apiKeyName"))
