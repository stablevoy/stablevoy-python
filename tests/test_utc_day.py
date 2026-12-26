from __future__ import annotations

from collections.abc import Callable

import pytest

from stablevoy.time.utc_day import is_utc_day

from .support import client


@pytest.mark.parametrize("day", ["2026-12-26", "2028-02-29", "0001-01-01"])
def test_knows_the_days_of_the_calendar(day: str) -> None:
    assert is_utc_day(day)


@pytest.mark.parametrize(
    "value",
    [
        "2026-02-29",
        "2026-02-31",
        "2026-13-01",
        "0000-01-01",
        "2026-1-01",
        "2026-01-01\n",
        "\u0662\u0660\u0662\u0666-01-01",
        "",
        None,
        20260101,
    ],
)
def test_refuses_anything_else(value: object) -> None:
    assert not is_utc_day(value)


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.invoices.list(created_from="2026-02-31"),
        lambda c: c.invoices.summary(created_from="2026-02-31", created_to="2026-03-31"),
        lambda c: c.subscriptions.list(created_from="2026-02-31"),
        lambda c: c.exports.transactions(created_from="2026-02-31", created_to="2026-03-31"),
    ],
)
def test_every_filter_refuses_a_day_that_does_not_exist_before_any_request(call: Callable[[object], object]) -> None:
    t = client()
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        call(t.client)
    assert t.opener.sent == []
