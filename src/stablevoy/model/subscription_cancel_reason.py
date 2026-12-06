from typing import Final


class SubscriptionCancelReason:
    """Why a subscription was cancelled (Subscription.cancel_reason)."""

    SHOP: Final = "shop"
    """Cancelled through the API or the dashboard."""
    PAYMENT_FAILED: Final = "payment_failed"
    """Past due for longer than the dunning window."""
    STORE_ARCHIVED: Final = "store_archived"
    """The store was archived."""
