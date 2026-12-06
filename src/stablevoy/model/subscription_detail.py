from __future__ import annotations

from dataclasses import dataclass

from stablevoy.model.fields import Fields
from stablevoy.model.subscription import Subscription
from stablevoy.model.subscription_period import SubscriptionPeriod


@dataclass(frozen=True)
class SubscriptionDetail:
    """A subscription with its last 24 periods, newest first (subscriptions.get() and cancel())."""

    subscription: Subscription
    periods: tuple[SubscriptionPeriod, ...]

    @classmethod
    def from_fields(cls, f: Fields) -> SubscriptionDetail:
        return cls(Subscription.from_fields(f), f.objects("periods", SubscriptionPeriod.from_fields))
