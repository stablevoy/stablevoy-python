from __future__ import annotations

import pytest

from stablevoy import ApiError, UnexpectedResponseError
from stablevoy.http.http_answer import HttpAnswer

from .support import answer, client, problem

ROWS = "type,invoice_id,amount\r\npayment,0b7e2f4c-8d1a-4c3b-9e5f-1a2b3c4d5e6f,19.99\r\n"


def csv(body: bytes = b"\xef\xbb\xbf" + ROWS.encode()) -> HttpAnswer:
    sent = answer(200, "")
    sent.headers.replace_header("Content-Type", "text/csv; charset=utf-8")
    return HttpAnswer(200, sent.headers, body)


def test_downloads_the_transactions_file_as_text_without_the_byte_order_mark_asking_for_csv() -> None:
    t = client(csv())
    assert t.client.exports.transactions(created_from="2026-11-01", created_to="2026-11-30") == ROWS
    assert (t.opener.last.method, t.opener.last.url) == (
        "GET",
        "https://api.stablevoy.com/v1/exports/transactions.csv?createdFrom=2026-11-01&createdTo=2026-11-30",
    )
    assert t.opener.last.headers["Accept"] == "text/csv"


def test_downloads_the_invoices_file_with_its_filters() -> None:
    t = client(csv(), csv())
    t.client.exports.invoices(created_from="2026-11-01", created_to="2026-11-30", status="paid", source="woocommerce")
    assert t.opener.last.url == (
        "https://api.stablevoy.com/v1/exports/invoices.csv?createdFrom=2026-11-01&createdTo=2026-11-30&status=paid&source=woocommerce"
    )
    t.client.exports.invoices(created_from="2026-11-01", created_to="2026-11-30")
    assert t.opener.last.url == "https://api.stablevoy.com/v1/exports/invoices.csv?createdFrom=2026-11-01&createdTo=2026-11-30"


def test_json_calls_still_ask_for_json() -> None:
    t = client(answer(200, []))
    t.client.platform.networks()
    assert t.opener.last.headers["Accept"] == "application/json"


def test_refuses_a_file_that_is_not_utf8() -> None:
    with pytest.raises(UnexpectedResponseError, match="not UTF-8"):
        client(csv(b"\xff\xfe")).client.exports.transactions(created_from="2026-11-01", created_to="2026-11-30")


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"created_from": "2026-11-1", "created_to": "2026-11-30"}, "created_from must be a UTC day"),
        ({"created_from": "2026-11-01", "created_to": "2026-13-45"}, "created_to must be a UTC day"),
        ({"created_from": "2026-11-01", "created_to": "2026-11-30", "status": "Paid; drop"}, "status must be a value"),
        ({"created_from": "2026-11-01", "created_to": "2026-11-30", "source": ""}, "source must be a value"),
    ],
)
def test_refuses_a_day_or_a_filter_it_cannot_send(kwargs: dict[str, str], message: str) -> None:
    t = client()
    with pytest.raises(ValueError, match=message):
        t.client.exports.invoices(**kwargs)
    assert t.opener.sent == []


@pytest.mark.parametrize("body", [b"", b"\xef\xbb\xbf"])
def test_refuses_a_file_without_its_header_row(body: bytes) -> None:
    with pytest.raises(UnexpectedResponseError, match="an empty file, without even its header row"):
        client(csv(body)).client.exports.transactions(created_from="2026-11-01", created_to="2026-11-30")


def test_passes_the_api_refusal_of_a_too_long_period_through() -> None:
    t = client(answer(400, problem(400, "invalid_export_period", "At most 366 days")))
    with pytest.raises(ApiError) as raised:
        t.client.exports.transactions(created_from="2025-01-01", created_to="2026-11-30")
    assert (raised.value.status, raised.value.code) == (400, "invalid_export_period")
