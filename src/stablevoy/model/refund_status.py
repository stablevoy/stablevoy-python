from typing import Final


class RefundStatus:
    """
    Refund statuses. A status is a plain string, so one added by a newer API version is kept, not lost; compare it with
    these values. COMPLETED and CANCELLED are final.
    """

    AWAITING_ADDRESS: Final = "awaiting_address"
    """Waits for the buyer to give the address on the refund page (refund_url)."""
    AWAITING_TRANSFER: Final = "awaiting_transfer"
    """The address is known: the merchant sends the refund from the payout wallet in the Stablevoy dashboard."""
    CONFIRMING: Final = "confirming"
    """The transfer was seen on chain and waits for the network's confirmations."""
    COMPLETED: Final = "completed"
    CANCELLED: Final = "cancelled"
