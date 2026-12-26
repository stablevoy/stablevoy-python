from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from stablevoy.model.event_invoice import EventInvoice
from stablevoy.model.fields import Fields
from stablevoy.model.refund import Refund
from stablevoy.model.refund_event_type import RefundEventType
from stablevoy.model.subscription import Subscription
from stablevoy.model.subscription_event_type import SubscriptionEventType
from stablevoy.model.subscription_invoice_failure import SubscriptionInvoiceFailure


@dataclass(frozen=True)
class WebhookEvent:
    """
    A verified webhook. Types: invoice.paid, invoice.overpaid, invoice.underpaid, invoice.expired, invoice.paid_late,
    invoice.on_hold, invoice.cancelled, invoice.payment_flagged, the six subscription.* types (SubscriptionEventType),
    store.payout_attention, store.payout_changed, api_key.leaked, webhook_secret.leaked and webhook.test.
    invoice.payment_flagged: a payment of a settled invoice was flagged by screening; the invoice keeps its status and
    ``data["payment"]`` holds the payment. subscription.*: ``subscription`` is the subscription; invoice_created and
    past_due also carry the period invoice in ``invoice`` and its plain link in ``checkout_url`` (build the anchored link
    with CheckoutLink.for_event); invoice_failed, and a past_due whose invoice was refused, carry ``failure``.
    store.payout_attention: the EVM payout wallet this store uses (its own or the account's) became unconfirmed or is
    fine again; ``invoice`` is None and ``data["payout"]`` holds status, source ("store" or "account"), blockedNetworks
    and dashboardUrl. Read stores.current() again for the current state. store.payout_changed: the payout wallet this
    store uses changed; ``data["payout"]`` holds family, address and source. A shop that anchors its payment links
    (CheckoutLink) shows the merchant the new wallet to confirm and never takes it from this event. api_key.leaked:
    GitHub found an API key of the store in public code and it was revoked; webhook_secret.leaked: the same for the
    webhook signing secret, which the merchant rotates; ``invoice`` is None for both. refund.* (RefundEventType):
    ``refund`` is the refund and ``invoice`` is None; read the invoice with invoices.get(refund.invoice_id) when you
    need it. One invoice can send several events with a paid status (invoice.paid, then invoice.overpaid when the buyer
    sends more, and invoice.payment_flagged), each with its own id, and they can arrive out of order. The id only
    recognises a repeated delivery: give the goods once per ``invoice.id``, saved in the same transaction as the credit,
    and compare amount_usd_cents with the order.
    """

    id: str
    type: str
    created_at: datetime
    invoice: EventInvoice | None
    """
    The invoice of an invoice.* event, or the period invoice of subscription.invoice_created and subscription.past_due;
    None otherwise.
    """
    data: dict[str, object]
    subscription: Subscription | None = None
    """The subscription of a subscription.* event, None for other types."""
    checkout_url: str | None = None
    """The plain payment link of the period invoice of a subscription event, None when there is none. Prefer CheckoutLink.for_event."""
    failure: SubscriptionInvoiceFailure | None = None
    """Why a period invoice was refused (subscription.invoice_failed, a past_due without invoice), None otherwise."""
    refund: Refund | None = None
    """The refund of a refund.* event, None for other types."""

    @classmethod
    def from_fields(cls, f: Fields) -> WebhookEvent:
        event_type = f.string("type")
        data = f.child("data")
        if RefundEventType.is_refund_event(event_type):
            return cls(f.string("id"), event_type, f.date("createdAt"), None, data.raw(), refund=Refund.from_fields(data.child("refund")))
        if SubscriptionEventType.is_subscription_event(event_type):
            return cls._subscription_event(f, event_type, data)
        invoice = EventInvoice.from_fields(data.child("invoice")) if event_type.startswith("invoice.") else None
        return cls(f.string("id"), event_type, f.date("createdAt"), invoice, data.raw())

    @classmethod
    def _subscription_event(cls, f: Fields, event_type: str, data: Fields) -> WebhookEvent:
        invoice, failure = _subscription_event_parts(event_type, data)
        return cls(
            f.string("id"),
            event_type,
            f.date("createdAt"),
            None if invoice is None else EventInvoice.from_fields(invoice),
            data.raw(),
            Subscription.from_fields(data.child("subscription")),
            None if invoice is None else invoice.string("checkoutUrl"),
            None if failure is None else SubscriptionInvoiceFailure.from_fields(failure),
        )


def _subscription_event_parts(event_type: str, data: Fields) -> tuple[Fields | None, Fields | None]:
    """
    The invoice and the failure each known type carries, required where the API always sends them: invoice_created has
    the invoice, invoice_failed the failure, past_due the invoice or, when it was refused, None and the failure. Other
    types, including ones a newer API adds, are read as far as they carry them.
    """
    if event_type == SubscriptionEventType.INVOICE_CREATED:
        return data.child("invoice"), None
    if event_type == SubscriptionEventType.INVOICE_FAILED:
        return None, data.child("failure")
    if event_type == SubscriptionEventType.PAST_DUE:
        invoice = data.nullable_child("invoice")
        return invoice, data.child("failure") if invoice is None else None
    raw = data.raw()
    return (data.nullable_child("invoice") if "invoice" in raw else None, data.nullable_child("failure") if "failure" in raw else None)
