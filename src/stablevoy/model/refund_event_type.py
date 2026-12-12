from typing import Final


class RefundEventType:
    """The webhook event types of refunds. They carry the refund and no invoice; see WebhookEvent."""

    ADDRESS_PROVIDED: Final = "refund.address_provided"
    """The buyer gave the address: the merchant can send the refund from the payout wallet in the dashboard."""
    COMPLETED: Final = "refund.completed"
    """The refund transfer has the network's confirmations: record the refund in the shop now."""
    CANCELLED: Final = "refund.cancelled"

    @staticmethod
    def is_refund_event(event_type: str) -> bool:
        """True for every refund.* event type, including ones a newer API adds."""
        return event_type.startswith("refund.")
