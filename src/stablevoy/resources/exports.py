from __future__ import annotations

import re

from stablevoy.errors.unexpected_response_error import UnexpectedResponseError
from stablevoy.http.transport import Transport
from stablevoy.time.utc_day import is_utc_day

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
        return self._file("/v1/exports/transactions.csv", _period(created_from, created_to))

    def invoices(self, *, created_from: str, created_to: str, status: str | None = None, source: str | None = None) -> str:
        """Invoices created in the period, one row each; status (InvoiceStatus) and source filter as in invoices.list()."""
        query = _period(created_from, created_to)
        for name, value in (("status", status), ("source", source)):
            if value is None:
                continue
            if not isinstance(value, str) or not _FILTER.fullmatch(value):
                raise ValueError(f'{name} must be a value such as "paid"')
            query[name] = value
        return self._file("/v1/exports/invoices.csv", query)

    def _file(self, path: str, query: dict[str, str | int]) -> str:
        """The file always has its header row, so an empty one is a broken answer, never a period without payments."""
        text = self._transport.get_text(path, query)
        if text == "":
            raise UnexpectedResponseError("The API answered with an empty file, without even its header row")
        return text


def _period(created_from: str, created_to: str) -> dict[str, str | int]:
    for name, value in (("created_from", created_from), ("created_to", created_to)):
        if not is_utc_day(value):
            raise ValueError(f"{name} must be a UTC day, YYYY-MM-DD")
    return {"createdFrom": created_from, "createdTo": created_to}
