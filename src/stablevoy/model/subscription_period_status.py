from typing import Final


class SubscriptionPeriodStatus:
    """Status of one billing period (SubscriptionPeriod.status)."""

    ISSUING: Final = "issuing"
    """Its invoice is still being tried; failure_reason says why it was refused so far."""
    INVOICED: Final = "invoiced"
    PAID: Final = "paid"
    UNPAID: Final = "unpaid"
    FAILED: Final = "failed"
    """No invoice could be made within 24 hours."""
    SKIPPED: Final = "skipped"
    """The period passed while the subscription was past due."""
