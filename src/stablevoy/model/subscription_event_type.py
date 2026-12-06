from typing import Final


class SubscriptionEventType:
    """The webhook event types of subscriptions. Each carries the subscription; see WebhookEvent for the other fields."""

    INVOICE_CREATED: Final = "subscription.invoice_created"
    """
    A period invoice was made: send the buyer its payment link (CheckoutLink.for_event). Not sent for the first period,
    which is in the create answer.
    """
    INVOICE_FAILED: Final = "subscription.invoice_failed"
    """A period invoice was refused (failure); it is tried again for 24 hours. Sent once per new reason."""
    PAST_DUE: Final = "subscription.past_due"
    """A period went unpaid. invoice is the second invoice for the same period, or None with failure when it was refused."""
    RECOVERED: Final = "subscription.recovered"
    """A past-due period was paid; the subscription is active again."""
    CANCELLED: Final = "subscription.cancelled"
    """See Subscription.cancel_reason."""
    ENDED: Final = "subscription.ended"

    @staticmethod
    def is_subscription_event(event_type: str) -> bool:
        """True for every subscription.* event type, including ones a newer API adds."""
        return event_type.startswith("subscription.")
