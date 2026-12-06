from __future__ import annotations

import re

_CURRENCY = re.compile(r"[A-Z]{3}")


def whole_positive(value: object) -> bool:
    """A whole number of 1 or more; a bool is not a number here."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def price_body(amount_usd_cents: int | None, amount: int | None, currency: str | None) -> dict[str, object]:
    """The price part of a request body, as invoices and subscriptions take it: amountUsdCents, or amount with currency, never both."""
    if amount_usd_cents is not None:
        if amount is not None or currency is not None:
            raise ValueError("Give amount_usd_cents, or amount with currency, not both")
        if not whole_positive(amount_usd_cents):
            raise ValueError("amount_usd_cents must be a positive whole number of US cents, for example 1999 for $19.99")
        return {"amountUsdCents": amount_usd_cents}
    if amount is None or currency is None:
        raise ValueError("Give amount_usd_cents, or amount with currency")
    if not whole_positive(amount):
        raise ValueError("amount must be a positive whole number of the smallest unit of the currency, for example 4999 for 49.99 EUR")
    # The list of currencies is the API's (currencies.list()); here only the shape of an ISO 4217 code.
    if not isinstance(currency, str) or not _CURRENCY.fullmatch(currency):
        raise ValueError("currency must be an ISO 4217 code in capitals, such as EUR")
    return {"amount": amount, "currency": currency}
