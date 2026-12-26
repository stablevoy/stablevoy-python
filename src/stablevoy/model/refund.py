from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.fields import Fields
from stablevoy.model.refund_address_refusal import RefundAddressRefusal
from stablevoy.model.refund_link_replacement import RefundLinkReplacement
from stablevoy.model.refund_sending import RefundSending
from stablevoy.model.refund_transfer import RefundTransfer
from stablevoy.model.token import Token


@dataclass(frozen=True)
class Refund:
    """
    A refund of a paid invoice. No API key can move funds: the merchant sends it from the store's payout wallet in the
    Stablevoy dashboard, and refund.completed arrives once the transfer is confirmed.
    """

    id: str
    invoice_id: str
    store_id: str
    status: str
    """See RefundStatus."""
    network: str
    token: Token
    amount: str
    """The exact amount to send, in the token's base units, as a decimal string."""
    refund_address: str | None
    """Where the refund goes; None until the buyer gives it."""
    address_source: str | None
    """Who gave the address, "buyer_link" or "merchant"; None until an address is known."""
    address_refusal: RefundAddressRefusal | None
    reason: str | None
    """Your one-line reason; never shown to the buyer."""
    created_via: str
    """Where the refund was made, "dashboard" or "api_key"."""
    senders: tuple[str, ...]
    """The payout wallets a transfer counts from."""
    transfer: RefundTransfer | None
    created_at: datetime
    address_set_at: datetime | None
    transfer_seen_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    paid_from: tuple[str, ...] | None = None
    """
    The wallets that paid the invoice on this network in this token. Compare refund_address with them before the refund is
    sent: another wallet is possible, but ask the buyer. None only in a webhook event recorded before the API sent it.
    """
    link_replacement: RefundLinkReplacement | None = None
    """None when the buyer link was never replaced."""
    sent: RefundSending | None = None
    """None when nothing was sent from the dashboard yet."""

    @classmethod
    def from_fields(cls, f: Fields) -> Refund:
        refusal = f.nullable_child("addressRefusal")
        transfer = f.nullable_child("transfer")
        carried = f.raw()
        replacement = f.nullable_child("linkReplacement") if "linkReplacement" in carried else None
        sent = f.nullable_child("sent") if "sent" in carried else None
        return cls(
            f.string("id"),
            f.string("invoiceId"),
            f.string("storeId"),
            f.string("status"),
            f.string("network"),
            Token.from_fields(f.child("token")),
            f.amount("amount"),
            f.nullable_string("refundAddress"),
            f.nullable_string("addressSource"),
            None if refusal is None else RefundAddressRefusal.from_fields(refusal),
            f.nullable_string("reason"),
            f.string("createdVia"),
            f.strings("senders"),
            None if transfer is None else RefundTransfer.from_fields(transfer),
            f.date("createdAt"),
            f.nullable_date("addressSetAt"),
            f.nullable_date("transferSeenAt"),
            f.nullable_date("completedAt"),
            f.nullable_date("cancelledAt"),
            f.strings("paidFrom") if "paidFrom" in carried else None,
            None if replacement is None else RefundLinkReplacement.from_fields(replacement),
            None if sent is None else RefundSending.from_fields(sent),
        )
