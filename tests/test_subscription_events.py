from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from stablevoy import (
    CheckoutLink,
    PayoutAnchor,
    PayoutMismatchError,
    SignatureError,
    SubscriptionEventType,
    UnexpectedResponseError,
    WebhookEvent,
    WebhookVerifier,
)

from .support import example

SECRET = "svwhsec_test_subscription_events"
NOW = 1_796_000_000
CHECKOUT_URL = "https://stablevoy.com/pay/?i=0b7e2f4c-8d1a-4c3b-9e5f-1a2b3c4d5e6f"
FAILURE = {
    "reason": "networks_unavailable",
    "message": "No network can take payments right now",
    "nextAttemptAt": "2026-12-06T12:10:00.000Z",
    "givesUpAt": "2026-12-07T12:00:00.000Z",
}


@dataclass
class At:
    now_seconds: int

    def now(self) -> int:
        return self.now_seconds


def subscription() -> dict[str, object]:
    sub = example("POST", "/v1/subscriptions", 201)["subscription"]
    assert isinstance(sub, dict)
    return sub


def invoice() -> dict[str, object]:
    return {**example("GET", "/v1/invoices/{invoiceId}", 200), "checkoutUrl": CHECKOUT_URL}


def payout() -> str:
    addresses = invoice()["depositAddresses"]
    assert isinstance(addresses, list)
    return str(addresses[0]["payoutAddress"])


def deliver(event_type: str, data: dict[str, object]) -> WebhookEvent:
    """Signs a body the way the API signs a delivery."""
    body = json.dumps(
        {"id": "5c1d2e3f-4a5b-4c6d-8e7f-9a0b1c2d3e4f", "type": event_type, "createdAt": "2026-12-06T12:00:00.000Z", "data": data}
    )
    v1 = hmac.new(SECRET.encode(), f"{NOW}.{body}".encode(), hashlib.sha256).hexdigest()
    return WebhookVerifier(SECRET, clock=At(NOW)).verify(body, f"t={NOW},v1={v1}")


def test_gives_the_subscription_the_period_invoice_and_its_link_of_invoice_created() -> None:
    event = deliver(SubscriptionEventType.INVOICE_CREATED, {"subscription": subscription(), "invoice": invoice()})
    assert event.subscription is not None
    assert event.subscription.id == subscription()["id"]
    assert event.invoice is not None
    assert event.invoice.id == invoice()["id"]
    assert event.checkout_url == CHECKOUT_URL
    assert event.failure is None


def test_gives_the_failure_of_invoice_failed_and_of_a_past_due_without_invoice() -> None:
    failed = deliver(SubscriptionEventType.INVOICE_FAILED, {"subscription": subscription(), "failure": FAILURE})
    assert failed.invoice is None
    assert failed.failure is not None
    assert (failed.failure.reason, failed.failure.message) == ("networks_unavailable", "No network can take payments right now")
    assert failed.failure.gives_up_at == datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
    past_due = deliver(
        SubscriptionEventType.PAST_DUE, {"subscription": {**subscription(), "status": "past_due"}, "invoice": None, "failure": FAILURE}
    )
    assert (past_due.invoice, past_due.checkout_url) == (None, None)
    assert past_due.failure is not None
    assert past_due.failure.reason == "networks_unavailable"


def test_gives_only_the_subscription_of_the_other_types() -> None:
    cancelled = deliver(
        SubscriptionEventType.CANCELLED,
        {
            "subscription": {
                **subscription(),
                "status": "cancelled",
                "cancelReason": "payment_failed",
                "cancelledAt": "2026-12-06T12:00:00.000Z",
            }
        },
    )
    assert cancelled.subscription is not None
    assert cancelled.subscription.cancel_reason == "payment_failed"
    assert (cancelled.invoice, cancelled.checkout_url, cancelled.failure) == (None, None, None)


def test_refuses_a_subscription_event_without_its_subscription() -> None:
    with pytest.raises(SignatureError, match="subscription is missing"):
        deliver(SubscriptionEventType.RECOVERED, {})


@pytest.mark.parametrize(
    ("event_type", "extra", "reason"),
    [
        (SubscriptionEventType.INVOICE_CREATED, {}, "invoice is missing"),
        (SubscriptionEventType.INVOICE_FAILED, {}, "failure is missing"),
        (SubscriptionEventType.PAST_DUE, {"invoice": None}, "failure is missing"),
        (SubscriptionEventType.PAST_DUE, {}, "invoice is missing"),
    ],
)
def test_refuses_a_known_type_without_what_it_always_carries(event_type: str, extra: dict[str, object], reason: str) -> None:
    with pytest.raises(SignatureError, match=reason):
        deliver(event_type, {"subscription": subscription(), **extra})


def test_reads_a_subscription_type_added_later_as_far_as_it_carries_an_invoice_and_a_failure() -> None:
    event = deliver("subscription.paused", {"subscription": subscription(), "invoice": invoice(), "failure": FAILURE})
    assert event.invoice is not None
    assert event.failure is not None
    assert (event.invoice.id, event.checkout_url, event.failure.reason) == (invoice()["id"], CHECKOUT_URL, "networks_unavailable")


def test_leaves_invoice_events_as_they_were() -> None:
    event = deliver("invoice.paid", {"invoice": invoice()})
    assert (event.subscription, event.checkout_url, event.failure) == (None, None, None)
    assert event.invoice is not None
    assert event.invoice.id == invoice()["id"]


def test_builds_the_anchored_link_of_the_period_invoice() -> None:
    event = deliver(SubscriptionEventType.PAST_DUE, {"subscription": subscription(), "invoice": invoice()})
    link = CheckoutLink().for_event(event, PayoutAnchor(evm=payout()))
    assert link.url == f"https://stablevoy.com/pay/?i={invoice()['id']}#payout=evm:{payout()}"


def test_refuses_a_link_of_another_site_and_a_wallet_the_shop_did_not_confirm() -> None:
    foreign = deliver(
        SubscriptionEventType.INVOICE_CREATED,
        {"subscription": subscription(), "invoice": {**invoice(), "checkoutUrl": "https://evil.example/pay/?i=1"}},
    )
    with pytest.raises(UnexpectedResponseError):
        CheckoutLink().for_event(foreign, PayoutAnchor(evm=payout()))
    event = deliver(SubscriptionEventType.INVOICE_CREATED, {"subscription": subscription(), "invoice": invoice()})
    with pytest.raises(PayoutMismatchError):
        CheckoutLink().for_event(event, PayoutAnchor(evm="0x" + "1" * 40))


def test_refuses_an_event_that_carries_no_invoice() -> None:
    event = deliver(SubscriptionEventType.PAST_DUE, {"subscription": subscription(), "invoice": None, "failure": FAILURE})
    with pytest.raises(ValueError, match=r"subscription\.past_due event carries no invoice"):
        CheckoutLink().for_event(event, PayoutAnchor(evm=payout()))


def test_tells_subscription_event_types() -> None:
    assert SubscriptionEventType.is_subscription_event("subscription.paused")
    assert not SubscriptionEventType.is_subscription_event("invoice.paid")
