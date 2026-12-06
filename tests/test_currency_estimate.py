from __future__ import annotations

import math

import pytest

from stablevoy import Currency, CurrencyRate, UnexpectedResponseError


def currency(code: str, exponent: int, usd_per_unit: str | None) -> Currency:
    return Currency(code, exponent, None, None, None if usd_per_unit is None else CurrencyRate(usd_per_unit, "ecb"))


def test_rounds_up_to_the_cent_as_the_api_does() -> None:
    assert currency("EUR", 2, "1.0992").estimate_usd_cents(4999) == 5495
    assert currency("JPY", 0, "0.0066").estimate_usd_cents(1500) == 990
    assert currency("JPY", 0, "0.0066").estimate_usd_cents(1501) == 991
    assert currency("USD", 2, "1").estimate_usd_cents(1999) == 1999
    assert currency("EUR", 2, "1.0992").estimate_usd_cents(0) == 0


def test_is_exact_where_floating_point_is_a_cent_off() -> None:
    # 0.50 EUR at 1.1 is exactly 55 cents; ceil(50 * 1.1) in floating point gives 56.
    assert math.ceil(50 * float("1.1")) == 56
    assert currency("EUR", 2, "1.1").estimate_usd_cents(50) == 55
    assert currency("XXX", 2, "0.07").estimate_usd_cents(100) == 7


def test_reads_a_rate_with_ten_decimal_places() -> None:
    assert currency("KRW", 0, "0.0006849315").estimate_usd_cents(100000) == 6850


def test_gives_none_when_no_invoice_in_the_currency_can_be_made_now() -> None:
    assert currency("EUR", 2, None).estimate_usd_cents(4999) is None


@pytest.mark.parametrize("amount", [-1, 1.5, True, "100"])
def test_refuses_the_amount(amount: object) -> None:
    with pytest.raises(ValueError, match="amount"):
        currency("EUR", 2, "1.0992").estimate_usd_cents(amount)  # type: ignore[arg-type]


@pytest.mark.parametrize("rate", ["1e3", "-1.1", "1.12345678901", "", " 1.1", "123456.1"])
def test_refuses_a_rate_that_is_not_a_plain_decimal(rate: str) -> None:
    with pytest.raises(UnexpectedResponseError):
        currency("EUR", 2, rate).estimate_usd_cents(100)
