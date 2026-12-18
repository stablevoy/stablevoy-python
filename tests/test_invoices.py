from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from stablevoy import ApiError, InvoiceSource, InvoiceStatus, UnexpectedResponseError, __version__

from .support import INVOICE_ID, answer, client, example, problem


def test_creates_an_invoice_with_the_key_the_idempotency_key_and_json() -> None:
    created = example("POST", "/v1/invoices", 201)
    t = client(answer(201, created))
    result = t.client.invoices.create(
        1999, external_reference="order-1042", return_url="https://shop.example/thanks", idempotency_key="order-1042"
    )
    sent = t.opener.last
    assert (sent.method, sent.url) == ("POST", "https://api.stablevoy.com/v1/invoices")
    assert sent.headers["Authorization"] == "Bearer sk_test_key"
    assert sent.headers["Idempotency-key"] == "order-1042"
    assert sent.headers["Content-type"] == "application/json"
    assert sent.headers["User-agent"].startswith(f"stablevoy-python/{__version__} Python/")
    assert sent.timeout == 30.0
    assert json.loads(sent.body or b"") == {
        "amountUsdCents": 1999,
        "externalReference": "order-1042",
        "returnUrl": "https://shop.example/thanks",
    }
    assert result.checkout_url == created["checkoutUrl"]
    assert result.invoice.id == created["id"]
    assert result.replayed == created["replayed"]
    assert result.invoice.expires_at.tzinfo is not None


def test_sends_only_the_fields_that_are_set() -> None:
    t = client(answer(201, example("POST", "/v1/invoices", 201)), answer(201, example("POST", "/v1/invoices", 201)))
    t.client.invoices.create(500)
    assert json.loads(t.opener.last.body or b"") == {"amountUsdCents": 500}
    assert "Idempotency-key" not in t.opener.last.headers
    t.client.invoices.create(700, external_reference="order-7")
    assert json.loads(t.opener.last.body or b"") == {"amountUsdCents": 700, "externalReference": "order-7"}


def test_sends_the_lifetime_of_the_invoice_when_given() -> None:
    t = client(answer(201, example("POST", "/v1/invoices", 201)))
    t.client.invoices.create(700, expires_in_minutes=1440)
    assert json.loads(t.opener.last.body or b"") == {"amountUsdCents": 700, "expiresInMinutes": 1440}


@pytest.mark.parametrize("minutes", [1.5, True, "60"])
def test_refuses_a_lifetime_that_is_no_whole_number(minutes: object) -> None:
    t = client()
    with pytest.raises(ValueError, match="expires_in_minutes"):
        t.client.invoices.create(700, expires_in_minutes=minutes)  # type: ignore[arg-type]
    assert t.opener.sent == []


def test_cancels_an_invoice_and_reads_it_back() -> None:
    invoice = {**example("POST", "/v1/invoices/{invoiceId}/cancel", 200), "status": InvoiceStatus.CANCELLED}
    t = client(answer(200, invoice))
    result = t.client.invoices.cancel(INVOICE_ID)
    sent = t.opener.last
    assert (sent.method, sent.url) == ("POST", f"https://api.stablevoy.com/v1/invoices/{INVOICE_ID}/cancel")
    assert "Idempotency-key" not in sent.headers
    assert result.status == "cancelled"
    assert not InvoiceStatus.is_paid(result.status)


def test_reports_an_invoice_that_can_no_longer_be_cancelled() -> None:
    t = client(
        answer(
            409, problem(409, "invoice_not_cancellable", "Only an invoice that is still waiting for its first payment can be cancelled.")
        )
    )
    with pytest.raises(ApiError) as raised:
        t.client.invoices.cancel(INVOICE_ID)
    assert (raised.value.status, raised.value.code) == (409, ApiError.INVOICE_NOT_CANCELLABLE)
    assert len(t.opener.sent) == 1


@pytest.mark.parametrize("invoice_id", ["..", "../stores", ""])
def test_refuses_to_cancel_an_invoice_id_that_is_no_uuid(invoice_id: str) -> None:
    t = client()
    with pytest.raises(ValueError, match="UUID"):
        t.client.invoices.cancel(invoice_id)
    assert t.opener.sent == []


@pytest.mark.parametrize("amount", [0, -1, 19.99, True, "1999"])
def test_refuses_an_amount_that_is_no_positive_whole_number(amount: object) -> None:
    t = client()
    with pytest.raises(ValueError, match="positive whole number"):
        t.client.invoices.create(amount)  # type: ignore[arg-type]
    assert t.opener.sent == []


def test_reads_an_invoice_with_its_payments() -> None:
    invoice = example("GET", "/v1/invoices/{invoiceId}", 200)
    payment = {
        "id": INVOICE_ID,
        "network": "tron",
        "amountDueUsdCents": 1500,
        "token": "USDT",
        "amount": "15000042",
        "txHash": "ab" * 32,
        "status": "confirmed",
        "screeningStatus": "clear",
        "detectedAt": "2026-10-25T10:00:00.000Z",
    }
    t = client(answer(200, {**invoice, "payments": [payment], "status": "paid"}))
    result = t.client.invoices.get(INVOICE_ID)
    assert t.opener.last.url == f"https://api.stablevoy.com/v1/invoices/{INVOICE_ID}"
    assert result.id == invoice["id"]
    assert result.is_paid()
    assert result.payments[0].detected_at == datetime(2026, 10, 25, 10, 0, tzinfo=UTC)
    assert result.payments[0].amount == "15000042"
    assert len(result.deposit_addresses) == len(invoice["depositAddresses"])  # type: ignore[arg-type]


@pytest.mark.parametrize("invoice_id", ["..", "../stores", "x?status=paid", "", INVOICE_ID[:-1], INVOICE_ID + "\n"])
def test_refuses_an_invoice_id_that_is_no_uuid_before_sending_anything(invoice_id: str) -> None:
    t = client()
    with pytest.raises(ValueError, match="UUID"):
        t.client.invoices.get(invoice_id)
    assert t.opener.sent == []


def test_lists_a_page_with_its_filters_and_by_default_fifty() -> None:
    page = example("GET", "/v1/invoices", 200)
    t = client(answer(200, page), answer(200, {"items": [], "nextCursor": None}))
    result = t.client.invoices.list(limit=20, cursor="cursor-1", status=InvoiceStatus.PAID)
    assert t.opener.last.url == "https://api.stablevoy.com/v1/invoices?limit=20&cursor=cursor-1&status=paid"
    assert len(result.items) > 0
    t.client.invoices.list()
    assert t.opener.last.url == "https://api.stablevoy.com/v1/invoices?limit=50"


# 5.5 used to pass and reach the API, which refused it; a bool is no page size either.
@pytest.mark.parametrize("limit", [0, 101, 5.5, True])
def test_refuses_a_page_size_outside_one_to_a_hundred(limit: int) -> None:
    t = client()
    with pytest.raises(ValueError, match="limit"):
        t.client.invoices.list(limit=limit)
    assert t.opener.sent == []


def test_walks_every_page() -> None:
    invoice = example("GET", "/v1/invoices/{invoiceId}", 200)
    t = client(answer(200, {"items": [invoice, invoice], "nextCursor": "next"}), answer(200, {"items": [invoice], "nextCursor": None}))
    assert len(list(t.client.invoices.all(status=InvoiceStatus.EXPIRED, page_size=2))) == 3
    assert [s.url for s in t.opener.sent] == [
        "https://api.stablevoy.com/v1/invoices?limit=2&status=expired",
        "https://api.stablevoy.com/v1/invoices?limit=2&cursor=next&status=expired",
    ]


def test_sends_the_filters_and_reads_the_source_of_each_listed_invoice() -> None:
    invoice = example("GET", "/v1/invoices/{invoiceId}", 200)
    items = [
        {**invoice, "source": {"kind": "plugin", "platform": "woocommerce", "apiKeyId": "k1"}},
        {**invoice, "source": {"kind": "api_key", "apiKeyId": "k2", "apiKeyName": "own code"}},
        {**invoice, "source": {"kind": "payment_link"}},
        {**invoice, "source": {"kind": "subscription", "subscriptionId": "s1", "periodIndex": 3, "periodAttempt": 2}},
        {**invoice, "source": None},
    ]
    t = client(answer(200, {"items": items, "nextCursor": None}))
    page = t.client.invoices.list(
        limit=10,
        status=InvoiceStatus.PAID,
        source=InvoiceSource.WOOCOMMERCE,
        created_from="2026-10-01",
        created_to="2026-10-31",
        search="order 1/2",
    )
    assert t.opener.last.url == (
        "https://api.stablevoy.com/v1/invoices?limit=10&status=paid&source=woocommerce&createdFrom=2026-10-01&createdTo=2026-10-31&q=order+1%2F2"
    )
    assert [i.source for i in page.items] == [
        InvoiceSource("plugin", "woocommerce", "k1", None),
        InvoiceSource("api_key", None, "k2", "own code"),
        InvoiceSource("payment_link", None, None, None),
        InvoiceSource("subscription", None, None, None, "s1", 3, 2),
        InvoiceSource("not_recorded", None, None, None),
    ]


def test_reads_the_source_of_a_single_invoice() -> None:
    t = client(answer(200, example("GET", "/v1/invoices/{invoiceId}", 200)))
    assert t.client.invoices.get(INVOICE_ID).source.kind == InvoiceSource.PLUGIN


@pytest.mark.parametrize("key", ["pricing", "source", "refundedAmount", "fullyRefunded", "shortfallUsdCents"])
def test_refuses_an_invoice_answer_without_a_field_the_api_always_sends(key: str) -> None:
    invoice = {k: v for k, v in example("GET", "/v1/invoices/{invoiceId}", 200).items() if k != key}
    t = client(answer(200, invoice))
    with pytest.raises(UnexpectedResponseError, match=rf"invoice\.{key} is missing"):
        t.client.invoices.get(INVOICE_ID)


def test_reads_the_shortfall_accepted_under_the_tolerance() -> None:
    t = client(answer(200, {**example("GET", "/v1/invoices/{invoiceId}", 200), "shortfallUsdCents": 80}))
    assert t.client.invoices.get(INVOICE_ID).shortfall_usd_cents == 80


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        ({"created_from": "1.10.2026"}, "created_from"),
        ({"created_to": "2026-10-1"}, "created_to"),
        ({"search": ""}, "search"),
        ({"search": "x" * 201}, "search"),
        # The API counts UTF-16 units, as JavaScript does: an emoji is two.
        ({"search": "😀" * 100 + "x"}, "search"),
    ],
)
def test_refuses_a_bad_filter_before_sending_anything(bad: dict[str, str], message: str) -> None:
    t = client()
    with pytest.raises(ValueError, match=message):
        t.client.invoices.list(**bad)  # type: ignore[arg-type]
    assert t.opener.sent == []


# The API takes 1 to 255 printable ASCII characters without spaces; anything else used to fail inside http.client.
@pytest.mark.parametrize("key", ["", "order 1", "order\n1", "заказ-1", "k" * 256])
def test_refuses_an_idempotency_key_the_api_would_refuse(key: str) -> None:
    t = client(answer(201, example("POST", "/v1/invoices", 201)))
    with pytest.raises(ValueError, match="idempotency key"):
        t.client.invoices.create(1999, idempotency_key=key)
    assert t.opener.sent == []


def test_sends_an_idempotency_key_as_long_as_the_api_allows() -> None:
    t = client(answer(201, example("POST", "/v1/invoices", 201)))
    t.client.invoices.create(1999, idempotency_key="k" * 255)
    assert t.opener.last.headers["Idempotency-key"] == "k" * 255


@pytest.mark.parametrize("search", ["я" * 200, "😀" * 100])
def test_sends_a_search_as_long_as_the_api_allows(search: str) -> None:
    t = client(answer(200, {"items": [], "nextCursor": None}))
    t.client.invoices.list(search=search)
    assert len(t.opener.sent) == 1


def test_walks_every_page_of_a_filter() -> None:
    t = client(answer(200, {"items": [], "nextCursor": None}))
    assert list(t.client.invoices.all(source=InvoiceSource.PAYMENT_LINK, page_size=50)) == []
    assert t.opener.last.url == "https://api.stablevoy.com/v1/invoices?limit=50&source=payment_link"


def test_invoice_status_tells_which_orders_can_be_fulfilled() -> None:
    assert [
        s for s in ("awaiting_payment", "paid", "overpaid", "paid_late", "underpaid", "expired", "on_hold") if InvoiceStatus.is_paid(s)
    ] == [
        "paid",
        "overpaid",
        "paid_late",
    ]
