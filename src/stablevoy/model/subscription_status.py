from typing import Final


class SubscriptionStatus:
    """
    Subscription statuses. A status is a plain string, so one added by a newer API version is kept, not lost; compare it
    with these values. CANCELLED and ENDED are final.
    """

    ACTIVE: Final = "active"
    PAST_DUE: Final = "past_due"
    """A period went unpaid; a second invoice for the same period is open until past_due_until."""
    CANCELLED: Final = "cancelled"
    """See cancel_reason."""
    ENDED: Final = "ended"
    """The last period of ends_after or ends_at has ended."""
