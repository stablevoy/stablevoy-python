from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields
from stablevoy.model.subscription import Subscription


@dataclass(frozen=True)
class SubscriptionPage:
    """One page of subscriptions, newest first; pass next_cursor to get the next page, None on the last one."""

    items: tuple[Subscription, ...]
    next_cursor: str | None

    @classmethod
    def from_fields(cls, f: Fields) -> SubscriptionPage:
        return cls(f.objects("items", Subscription.from_fields), f.nullable_string("nextCursor"))
