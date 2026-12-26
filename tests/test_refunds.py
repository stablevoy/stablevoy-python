from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime

import pytest

from stablevoy import (
    ApiError,
    RefundableAmount,
    RefundAddressRefusal,
    RefundedAmount,
    RefundEventType,
    RefundLinkReplacement,
    RefundSending,
    RefundStatus,
    RefundTransfer,
    Token,
    WebhookEvent,
    WebhookVerifier,
)

from .support import answer, client, example, problem

INVOICE_ID = "0b7e2f4c-8d1a-4c3b-9e5f-1a2b3c4d5e6f"
REFUND_ID = "2c4e6a8b-1d3f-4a5b-9c7d-0e2f4a6b8c1d"
API = "https://api.stablevoy.com"
USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
BUYER = "0x3f5ce5fbfe3e9af3971dd833d26ba9b5c936f0be"


def test_create_sends_every_field_with_the_idempotency_key_and_reads_the_refund_and_the_buyer_link() -> None:
    created = example("POST", "/v1/invoices/{invoiceId}/refunds", 201)
    t = client(answer(201, created))
    result = t.client.refunds.create(
        INVOICE_ID,
        amount="12.50",
        currency="EUR",
        network="base",
        token=USDC,
        refund_address=BUYER,
        reason="Out of stock",
        idempotency_key="order-1001-refund-1",
    )
    assert (t.opener.last.method, t.opener.last.url) == ("POST", f"{API}/v1/invoices/{INVOICE_ID}/refunds")
    assert t.opener.last.headers["Idempotency-key"] == "order-1001-refund-1"
    assert json.loads(t.opener.last.body or b"") == {
        "amount": "12.50",
        "currency": "EUR",
        "network": "base",
        "token": USDC,
        "refundAddress": BUYER,
        "reason": "Out of stock",
    }
    assert result.refund_url == created["refundUrl"]
    r = result.refund
    assert (r.id, r.invoice_id, r.status, r.network, r.amount, r.refund_address, r.address_refusal, r.transfer, r.created_via) == (
        REFUND_ID,
        INVOICE_ID,
        RefundStatus.AWAITING_ADDRESS,
        "base",
        "19990000",
        None,
        None,
        None,
        "api_key",
    )
    assert r.token == Token("USDC", USDC, 6)
    assert r.created_at == datetime.fromisoformat("2026-12-12T10:00:00.000Z")


def test_reads_who_paid_the_last_link_and_the_last_transaction_sent() -> None:
    documented = example("POST", "/v1/invoices/{invoiceId}/refunds", 201)["refund"]
    assert isinstance(documented, dict)
    sent = {
        **documented,
        "paidFrom": [BUYER],
        "linkReplacement": {"at": "2026-12-26T09:00:00.000Z", "apiKeyName": None},
        "sent": {"txHash": "0xabc", "at": "2026-12-26T10:00:00.000Z", "explorerUrl": "https://basescan.org/tx/0xabc"},
    }
    refund = client(answer(200, sent)).client.refunds.get(REFUND_ID)
    assert refund.paid_from == (BUYER,)
    assert refund.link_replacement == RefundLinkReplacement(datetime.fromisoformat("2026-12-26T09:00:00Z"), None)
    assert refund.sent == RefundSending("0xabc", datetime.fromisoformat("2026-12-26T10:00:00Z"), "https://basescan.org/tx/0xabc")


def test_reads_a_refund_recorded_before_the_api_sent_those_fields() -> None:
    documented = example("POST", "/v1/invoices/{invoiceId}/refunds", 201)["refund"]
    assert isinstance(documented, dict)
    older = {key: value for key, value in documented.items() if key not in ("paidFrom", "linkReplacement", "sent")}
    refund = client(answer(200, older)).client.refunds.get(REFUND_ID)
    assert (refund.paid_from, refund.link_replacement, refund.sent) == (None, None, None)


def test_create_sends_an_empty_body_for_a_full_refund_and_no_key_when_none_is_given() -> None:
    t = client(answer(201, example("POST", "/v1/invoices/{invoiceId}/refunds", 201)))
    t.client.refunds.create(INVOICE_ID)
    assert json.loads(t.opener.last.body or b"") == {}
    assert "Idempotency-key" not in t.opener.last.headers


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"invoice_id": "order-1"}, "An invoice id is a UUID"),
        ({"amount": "1"}, "amount and currency go together"),
        ({"currency": "USD"}, "amount and currency go together"),
        ({"amount": "1,5", "currency": "USD"}, "plain decimal string"),
        ({"amount": 12.5, "currency": "USD"}, "plain decimal string"),
        ({"amount": "1" * 25, "currency": "USD"}, "plain decimal string"),
        ({"amount": "1", "currency": "usd"}, "3 to 10 capital letters"),
        ({"network": ""}, "network must be 1 to 64 characters"),
        ({"token": 5}, "token must be 1 to 64 characters"),
        ({"refund_address": "x" * 65}, "refund_address must be 1 to 64 characters"),
        ({"reason": "x" * 201}, "reason must be 1 to 200 characters"),
        ({"reason": "\U0001f600" * 101}, "reason must be 1 to 200 characters"),
        ({"idempotency_key": "has space"}, "idempotency key"),
    ],
)
def test_create_refuses_bad_input_before_any_request(kwargs: dict[str, object], message: str) -> None:
    t = client()
    invoice_id = kwargs.pop("invoice_id", INVOICE_ID)
    with pytest.raises(ValueError, match=message):
        t.client.refunds.create(invoice_id, **kwargs)  # type: ignore[arg-type]
    assert t.opener.sent == []


def test_create_passes_the_api_refusal_through_with_its_code() -> None:
    t = client(answer(409, problem(409, "refunds_unavailable_with_plugin", "Refund this order from the order screen of your shop.")))
    with pytest.raises(ApiError) as raised:
        t.client.refunds.create(INVOICE_ID)
    assert (raised.value.status, raised.value.code) == (409, "refunds_unavailable_with_plugin")


def test_lists_the_refunds_of_an_invoice_with_what_is_left_to_refund() -> None:
    t = client(answer(200, example("GET", "/v1/invoices/{invoiceId}/refunds", 200)))
    result = t.client.refunds.list(INVOICE_ID)
    assert (t.opener.last.method, t.opener.last.url) == ("GET", f"{API}/v1/invoices/{INVOICE_ID}/refunds")
    assert [r.id for r in result.refunds] == [REFUND_ID]
    assert result.refundable == (RefundableAmount("base", USDC, 6, "19990000", "0"),)


def test_gets_a_completed_refund_with_its_transfer_and_dates() -> None:
    t = client(answer(200, example("GET", "/v1/refunds/{refundId}", 200)))
    r = t.client.refunds.get(REFUND_ID)
    assert (t.opener.last.method, t.opener.last.url) == ("GET", f"{API}/v1/refunds/{REFUND_ID}")
    assert (r.status, r.address_source, r.reason, r.senders) == (
        RefundStatus.COMPLETED,
        "buyer_link",
        "Out of stock",
        ("0x8ba1f109551bd432803012645ac136ddd64dba72",),
    )
    tx = "0x9b2f0e4c1a7d3b5e8f6a2c4d0e1b3a5c7d9f2e4b6a8c0d1e3f5a7b9c2d4e6f8a"
    assert r.transfer == RefundTransfer(tx, "0x8ba1f109551bd432803012645ac136ddd64dba72", 23456789, f"https://basescan.org/tx/{tx}")
    assert r.completed_at == datetime.fromisoformat("2026-12-12T11:03:00.000Z")
    assert r.cancelled_at is None


def test_reads_an_address_refused_by_screening() -> None:
    refund = {
        **example("GET", "/v1/refunds/{refundId}", 200),
        "status": "awaiting_address",
        "addressRefusal": {"code": "sanctioned_address", "at": "2026-12-12T10:10:00.000Z"},
    }
    r = client(answer(200, refund)).client.refunds.get(REFUND_ID)
    assert r.address_refusal == RefundAddressRefusal("sanctioned_address", datetime.fromisoformat("2026-12-12T10:10:00.000Z"))


def test_cancels_a_refund_and_makes_a_new_buyer_link() -> None:
    link = example("POST", "/v1/refunds/{refundId}/link", 200)
    t = client(answer(200, example("POST", "/v1/refunds/{refundId}/cancel", 200)), answer(200, link))
    assert t.client.refunds.cancel(REFUND_ID).status == RefundStatus.CANCELLED
    assert (t.opener.last.method, t.opener.last.url, t.opener.last.body) == ("POST", f"{API}/v1/refunds/{REFUND_ID}/cancel", b"{}")
    assert t.client.refunds.new_link(REFUND_ID) == link["refundUrl"]
    assert (t.opener.last.method, t.opener.last.url) == ("POST", f"{API}/v1/refunds/{REFUND_ID}/link")


def test_refuses_an_id_that_is_not_a_uuid() -> None:
    t = client()
    with pytest.raises(ValueError, match="A refund id is a UUID"):
        t.client.refunds.get("../stores")
    with pytest.raises(ValueError, match="An invoice id is a UUID"):
        t.client.refunds.list("1")
    with pytest.raises(ValueError, match="A refund id is a UUID"):
        t.client.refunds.cancel("1")
    with pytest.raises(ValueError, match="A refund id is a UUID"):
        t.client.refunds.new_link("1")
    assert t.opener.sent == []


def test_reads_the_invoice_refund_fields() -> None:
    invoice = {
        **example("GET", "/v1/invoices/{invoiceId}", 200),
        "refundedAmount": [{"network": "base", "token": USDC, "amount": "5000000"}],
        "fullyRefunded": False,
    }
    read = client(answer(200, invoice)).client.invoices.get(INVOICE_ID)
    assert (read.refunded_amount, read.fully_refunded) == ((RefundedAmount("base", USDC, "5000000"),), False)


SECRET = "svwhsec_test_refund_events"
NOW = 1_796_000_000


@dataclass
class At:
    now_seconds: int

    def now(self) -> int:
        return self.now_seconds


def deliver(event_type: str, data: dict[str, object]) -> WebhookEvent:
    body = json.dumps(
        {"id": "5c1d2e3f-4a5b-4c6d-8e7f-9a0b1c2d3e4f", "type": event_type, "createdAt": "2026-12-12T11:03:05.000Z", "data": data}
    )
    v1 = hmac.new(SECRET.encode(), f"{NOW}.{body}".encode(), hashlib.sha256).hexdigest()
    return WebhookVerifier(SECRET, 300, At(NOW)).verify(body, f"t={NOW},v1={v1}")


@pytest.mark.parametrize("event_type", [RefundEventType.ADDRESS_PROVIDED, RefundEventType.COMPLETED, RefundEventType.CANCELLED])
def test_gives_the_refund_of_every_refund_event_and_no_invoice(event_type: str) -> None:
    event = deliver(event_type, {"refund": example("GET", "/v1/refunds/{refundId}", 200)})
    assert RefundEventType.is_refund_event(event.type)
    assert (event.invoice, event.subscription) == (None, None)
    assert event.refund is not None
    assert (event.refund.id, event.refund.invoice_id, event.refund.status) == (REFUND_ID, INVOICE_ID, RefundStatus.COMPLETED)


def test_gives_no_refund_on_other_events() -> None:
    event = deliver("invoice.paid", {"invoice": example("GET", "/v1/invoices/{invoiceId}", 200)})
    assert event.refund is None
    assert not RefundEventType.is_refund_event(event.type)
