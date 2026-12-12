from __future__ import annotations

import re
from datetime import date

from stablevoy.http.transport import Transport

_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_FILTER = re.compile(r"[a-z_]{1,32}")


class Exports:
    """
    CSV files for accounting of the store the API key belongs to, returned as text with its header row. The API sends
    UTF-8 with a byte order mark for spreadsheets; the returned string has no mark, so prepend "\\ufeff" when saving a
    file for Excel. A period is whole UTC days, both included, at most 366 days (the API refuses more).
    """

    def __init__(self, transport: Transport) -> None:
        self._transport = transport

    def transactions(self, *, created_from: str, created_to: str) -> str:
        """Payments confirmed and refunds completed in the period, one row each, with fees and transaction hashes."""
        return self._transport.get_text("/v1/exports/transactions.csv", _period(created_from, created_to))

    def invoices(self, *, created_from: str, created_to: str, status: str | None = None, source: str | None = None) -> str:
        """Invoices created in the period, one row each; status (InvoiceStatus) and source filter as in invoices.list()."""
        query = _period(created_from, created_to)
        for name, value in (("status", status), ("source", source)):
            if value is None:
                continue
            if not isinstance(value, str) or not _FILTER.fullmatch(value):
                raise ValueError(f'{name} must be a value such as "paid"')
            query[name] = value
        return self._transport.get_text("/v1/exports/invoices.csv", query)


def _period(created_from: str, created_to: str) -> dict[str, str | int]:
    for name, value in (("created_from", created_from), ("created_to", created_to)):
        if not isinstance(value, str) or not _DAY.fullmatch(value):
            raise ValueError(f"{name} must be a UTC day, YYYY-MM-DD")
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError(f"{name} must be a UTC day, YYYY-MM-DD") from None
    return {"createdFrom": created_from, "createdTo": created_to}
