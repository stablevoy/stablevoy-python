from __future__ import annotations

import re
from dataclasses import dataclass

from stablevoy.errors.unexpected_response_error import UnexpectedResponseError
from stablevoy.model.currency_rate import CurrencyRate
from stablevoy.model.fields import Fields
from stablevoy.model.market_rate import MarketRate
from stablevoy.model.store_rate import StoreRate

_DECIMAL = re.compile(r"(\d{1,5})(?:\.(\d{1,10}))?")


@dataclass(frozen=True)
class Currency:
    """One currency an invoice can be priced in, with its rates (GET /v1/currencies, GET /v1/stores/{id}/currencies)."""

    code: str
    """ISO 4217 code, or the code the store gave its own currency, such as COINS."""
    exponent: int
    """Decimal places of the smallest unit: 2 for EUR (amount 1999 is 19.99), 0 for JPY."""
    market: MarketRate | None
    """None for USD, for the store's own currency and before the first refresh."""
    store: StoreRate | None
    """The store's own rate (store list only); None when the store uses the market rate."""
    effective: CurrencyRate | None
    """The rate an invoice created now would use; None: an invoice in this currency is refused right now."""
    name: str | None = None
    """The name the store gave its own currency; None for a listed one, or when the API answered without it."""
    custom: bool | None = None
    """
    True for a currency the store added itself: it is in for_store() only, and its rate is the merchant's. None only when
    the API answered without it.
    """

    @classmethod
    def from_fields(cls, f: Fields) -> Currency:
        market = f.nullable_child("market")
        store = f.nullable_child("store")
        effective = f.nullable_child("effective")
        carried = f.raw()
        return cls(
            f.string("code"),
            f.integer("exponent"),
            None if market is None else MarketRate.from_fields(market),
            None if store is None else StoreRate.from_fields(store),
            None if effective is None else CurrencyRate.from_fields(effective),
            f.nullable_string("name") if "name" in carried else None,
            f.boolean("custom") if "custom" in carried else None,
        )

    def estimate_usd_cents(self, amount: int) -> int | None:
        """
        An amount in this currency's smallest unit as US cents, rounded up as the API rounds it when it creates an invoice,
        at the rate an invoice created now would use (``effective``). Integer math only, so the result is the API's to the
        cent. Use it to check a cart total against the store's invoice range before creating the invoice; the API still
        converts the real price at creation. Returns None when the currency has no usable rate right now (``effective``
        None): an invoice in it would be refused with exchange_rate_unavailable.
        """
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            raise ValueError(
                "amount must be a whole number of the smallest unit of the currency, 0 or more, for example 4999 for 49.99 EUR"
            )
        if self.effective is None:
            return None
        match = _DECIMAL.fullmatch(self.effective.usd_per_unit)
        if match is None:
            raise UnexpectedResponseError(f"The rate of {self.code} is not a plain decimal: {self.effective.usd_per_unit}")
        whole: str = match.group(1)
        fraction: str = match.group(2) or ""
        # cents = amount / 10^exponent * usdPerUnit * 100, usdPerUnit = scaled rate / 10^fraction digits; rounded up.
        numerator: int = amount * int(whole + fraction) * 100
        denominator: int = 10 ** (self.exponent + len(fraction))
        return -(-numerator // denominator)
