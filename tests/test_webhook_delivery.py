from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import cast

import pytest

from stablevoy import ApiError, RateLimitedError, Stablevoy, UnexpectedResponseError, WebhookDeliveryAttempt, WebhookEventRecord

from .support import answer, client, example, problem

STORE = "7c3360b5-e8cc-4775-8a13-7324d4f1296e"
EVENT = "7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
EVENT_PATH = "/v1/stores/{storeId}/webhook-events/{eventId}"


def test_sends_a_test_event_and_returns_its_id() -> None:
    body = example("POST", "/v1/stores/{storeId}/webhook/test", 202)
    t = client(answer(202, body))
    assert t.client.stores.send_test_webhook(STORE) == body["eventId"]
    assert (t.opener.last.method, t.opener.last.url) == ("POST", f"https://api.stablevoy.com/v1/stores/{STORE}/webhook/test")


def test_names_a_store_without_a_webhook_url_and_a_used_up_allowance_and_does_not_repeat_the_request() -> None:
    t = client(
        answer(409, problem(409, "webhook_not_configured", "The store has no webhook URL")),
        answer(429, problem(429, "rate_limited", "Too many test events")),
    )
    with pytest.raises(ApiError) as refused:
        t.client.stores.send_test_webhook(STORE)
    assert refused.value.code == ApiError.WEBHOOK_NOT_CONFIGURED
    with pytest.raises(RateLimitedError):
        t.client.stores.send_test_webhook(STORE)
    assert len(t.opener.sent) == 2


def test_reads_a_delivered_event() -> None:
    t = client(answer(200, example("GET", EVENT_PATH, 200)))
    event = t.client.stores.webhook_event(STORE, EVENT)
    assert t.opener.last.url == f"https://api.stablevoy.com/v1/stores/{STORE}/webhook-events/{EVENT}"
    assert (event.delivery_status, event.attempts, event.last_error) == (WebhookEventRecord.DELIVERED, 1, None)
    assert event.deliveries == (WebhookDeliveryAttempt(1, 200, None, 182, datetime(2026, 10, 16, 12, 0, 1, tzinfo=UTC)),)


def test_reads_what_the_endpoint_answered_to_a_refused_event() -> None:
    refused = {
        "id": EVENT,
        "type": "webhook.test",
        "deliveryStatus": "pending",
        "attempts": 2,
        "nextAttemptAt": "2026-10-16T12:02:31.000Z",
        "lastError": "Timed out",
        "createdAt": "2026-10-16T12:00:00.000Z",
        "deliveries": [
            {
                "attempt": 1,
                "statusCode": 403,
                "error": "Endpoint answered HTTP 403",
                "durationMs": 95,
                "attemptedAt": "2026-10-16T12:00:01.000Z",
            },
            {"attempt": 2, "statusCode": None, "error": "Timed out", "durationMs": 10000, "attemptedAt": "2026-10-16T12:00:31.000Z"},
        ],
    }
    assert client(answer(200, refused)).client.stores.webhook_event(STORE, EVENT) == WebhookEventRecord(
        EVENT,
        "webhook.test",
        WebhookEventRecord.PENDING,
        2,
        datetime(2026, 10, 16, 12, 2, 31, tzinfo=UTC),
        "Timed out",
        datetime(2026, 10, 16, 12, 0, tzinfo=UTC),
        (
            WebhookDeliveryAttempt(1, 403, "Endpoint answered HTTP 403", 95, datetime(2026, 10, 16, 12, 0, 1, tzinfo=UTC)),
            WebhookDeliveryAttempt(2, None, "Timed out", 10000, datetime(2026, 10, 16, 12, 0, 31, tzinfo=UTC)),
        ),
    )


def test_refuses_an_event_without_its_deliveries() -> None:
    body = example("GET", EVENT_PATH, 200)
    del body["deliveries"]
    with pytest.raises(UnexpectedResponseError, match=r"webhook event\.deliveries is missing"):
        client(answer(200, body)).client.stores.webhook_event(STORE, EVENT)


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda c: c.stores.send_test_webhook(".."), "A store id is a UUID"),
        (lambda c: c.stores.webhook_event("..", EVENT), "A store id is a UUID"),
        (lambda c: c.stores.webhook_event(STORE, "../secret"), "An event id is a UUID"),
        (lambda c: c.invoices.get(cast("str", None)), "An invoice id is a UUID"),
    ],
)
def test_refuses_an_id_that_is_not_a_uuid_before_a_request(call: Callable[[Stablevoy], object], message: str) -> None:
    t = client()
    with pytest.raises(ValueError, match=message):
        call(t.client)
    assert t.opener.sent == []
