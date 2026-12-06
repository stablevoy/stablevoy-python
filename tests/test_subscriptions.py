from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta, timezone

import pytest

from stablevoy import SubscriptionInterval, SubscriptionStatus, UnexpectedResponseError, ValidationError

from .support import answer, client, example, problem

ID = "7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"


def test_sends_every_field_and_reads_the_subscription_and_its_first_invoice() -> None:
    created = example("POST", "/v1/subscriptions", 201)
    t = client(answer(201, created))
    result = t.client.subscriptions.create(
        amount=1850,
        currency="EUR",
        interval=SubscriptionInterval.WEEK,
        interval_count=2,
        starts_at=datetime(2027, 1, 1, 2, 0, tzinfo=timezone(timedelta(hours=2))),
        ends_after=12,
        payment_window_minutes=4320,
        external_reference="customer-77-gold",
        return_url="https://shop.example/thanks",
        idempotency_key="customer-77-gold",
    )
    assert (t.opener.last.method, t.opener.last.url) == ("POST", "https://api.stablevoy.com/v1/subscriptions")
    assert t.opener.last.headers["Idempotency-key"] == "customer-77-gold"
    assert json.loads(t.opener.last.body or b"") == {
        "amount": 1850,
        "currency": "EUR",
        "interval": "week",
        "intervalCount": 2,
        "endsAfter": 12,
        "paymentWindowMinutes": 4320,
        "startsAt": "2027-01-01T00:00:00.000Z",
        "externalReference": "customer-77-gold",
        "returnUrl": "https://shop.example/thanks",
    }
    sub = created["subscription"]
    assert isinstance(sub, dict)
    s = result.subscription
    assert (s.id, s.status, s.interval, s.payment_window_minutes, s.ends_at) == (sub["id"], SubscriptionStatus.ACTIVE, "month", 4320, None)
    assert s.next_period_at == datetime.fromisoformat(str(sub["nextPeriodAt"]))
    invoice = created["invoice"]
    assert isinstance(invoice, dict)
    assert result.invoice is not None
    assert result.invoice.invoice.id == invoice["id"]
    assert "/pay/?i=" in result.invoice.checkout_url
    assert result.replayed == created["replayed"]


def test_reads_a_subscription_that_starts_later_without_an_invoice() -> None:
    t = client(answer(201, {**example("POST", "/v1/subscriptions", 201), "invoice": None}))
    result = t.client.subscriptions.create(1999, interval=SubscriptionInterval.MONTH, ends_at=datetime(2027, 6, 1, tzinfo=UTC))
    assert result.invoice is None
    assert json.loads(t.opener.last.body or b"") == {"amountUsdCents": 1999, "interval": "month", "endsAt": "2027-06-01T00:00:00.000Z"}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"interval": "month"},
        {"amount_usd_cents": 100, "amount": 100, "currency": "EUR", "interval": "month"},
        {"amount_usd_cents": 100, "interval": "fortnight"},
        {"amount_usd_cents": 100, "interval": "month", "interval_count": 0},
        {"amount_usd_cents": 100, "interval": "month", "payment_window_minutes": True},
        {"amount_usd_cents": 100, "interval": "month", "ends_after": 3, "ends_at": datetime(2027, 6, 1, tzinfo=UTC)},
        {"amount_usd_cents": 100, "interval": "month", "starts_at": datetime(2027, 1, 1)},
        {"amount_usd_cents": 100, "interval": "month", "idempotency_key": "customer 77"},
    ],
)
def test_refuses_a_request_of_the_wrong_shape_before_sending_anything(kwargs: dict[str, object]) -> None:
    t = client()
    with pytest.raises(ValueError):  # noqa: PT011 - the messages are checked where they matter
        t.client.subscriptions.create(**kwargs)  # type: ignore[arg-type]
    assert t.opener.sent == []


def test_passes_on_the_code_of_a_refusal() -> None:
    t = client(answer(422, problem(422, "invalid_payment_window", "The payment window is longer than one period")))
    with pytest.raises(ValidationError) as caught:
        t.client.subscriptions.create(1999, interval=SubscriptionInterval.DAY, payment_window_minutes=10080)
    assert caught.value.code == "invalid_payment_window"


def test_refuses_an_answer_without_the_subscription() -> None:
    created = {k: v for k, v in example("POST", "/v1/subscriptions", 201).items() if k != "subscription"}
    with pytest.raises(UnexpectedResponseError):
        client(answer(201, created)).client.subscriptions.create(1999, interval=SubscriptionInterval.MONTH)


def test_reads_one_subscription_with_its_periods_and_their_invoices() -> None:
    detail = example("GET", "/v1/subscriptions/{subscriptionId}", 200)
    t = client(answer(200, detail))
    result = t.client.subscriptions.get(ID)
    assert t.opener.last.url == f"https://api.stablevoy.com/v1/subscriptions/{ID}"
    periods = detail["periods"]
    assert isinstance(periods, list)
    period = periods[0]
    first = result.periods[0]
    assert (first.index, first.status, first.attempts, first.failure_reason) == (
        period["index"],
        period["status"],
        period["attempts"],
        period["failureReason"],
    )
    assert first.start == datetime.fromisoformat(period["start"])
    assert len(first.invoices) == len(period["invoices"])
    assert result.subscription.id == detail["id"]


@pytest.mark.parametrize("bad_id", ["../invoices", "7a1b2c3d", ""])
def test_refuses_a_bad_id_before_sending_anything(bad_id: str) -> None:
    t = client()
    with pytest.raises(ValueError, match="UUID"):
        t.client.subscriptions.get(bad_id)
    with pytest.raises(ValueError, match="UUID"):
        t.client.subscriptions.cancel(bad_id, at_period_end=True)
    assert t.opener.sent == []


def test_lists_with_filters_and_walks_every_page() -> None:
    page = example("GET", "/v1/subscriptions", 200)
    t = client(answer(200, {**page, "nextCursor": ID}), answer(200, page))
    ids = [
        s.id
        for s in t.client.subscriptions.all(
            status=SubscriptionStatus.PAST_DUE, external_reference="customer 77", created_from="2026-11-01", page_size=20
        )
    ]
    assert len(ids) == 2
    assert [s.url for s in t.opener.sent] == [
        "https://api.stablevoy.com/v1/subscriptions?limit=20&status=past_due&externalReference=customer+77&createdFrom=2026-11-01",
        f"https://api.stablevoy.com/v1/subscriptions?limit=20&cursor={ID}&status=past_due&externalReference=customer+77&createdFrom=2026-11-01",
    ]


def test_lists_the_first_page_without_filters() -> None:
    t = client(answer(200, example("GET", "/v1/subscriptions", 200)))
    t.client.subscriptions.list()
    assert t.opener.last.url == "https://api.stablevoy.com/v1/subscriptions?limit=50"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"limit": 0},
        {"limit": 101},
        {"limit": True},
        {"created_from": "1.11.2026"},
        {"external_reference": ""},
        {"external_reference": "a" * 201},
        {"cursor": "next"},
    ],
)
def test_refuses_bad_list_options(kwargs: dict[str, object]) -> None:
    t = client()
    with pytest.raises(ValueError):  # noqa: PT011 - every option has its own message
        t.client.subscriptions.list(**kwargs)  # type: ignore[arg-type]
    assert t.opener.sent == []


def test_cancels_at_the_end_of_the_period_or_now_as_asked() -> None:
    cancelled = example("POST", "/v1/subscriptions/{subscriptionId}/cancel", 200)
    t = client(answer(200, cancelled), answer(200, cancelled))
    assert t.client.subscriptions.cancel(ID, at_period_end=True).subscription.cancel_at_period_end == cancelled["cancelAtPeriodEnd"]
    assert (t.opener.last.method, t.opener.last.url) == ("POST", f"https://api.stablevoy.com/v1/subscriptions/{ID}/cancel")
    assert json.loads(t.opener.last.body or b"") == {"atPeriodEnd": True}
    t.client.subscriptions.cancel(ID, at_period_end=False)
    assert json.loads(t.opener.last.body or b"") == {"atPeriodEnd": False}


def test_never_takes_a_truthy_value_for_the_cancel_choice() -> None:
    t = client()
    with pytest.raises(TypeError, match="at_period_end"):
        t.client.subscriptions.cancel(ID, at_period_end="no")  # type: ignore[arg-type]
    assert t.opener.sent == []
