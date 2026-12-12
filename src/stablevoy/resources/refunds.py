from __future__ import annotations

import re

from stablevoy.http.transport import Transport
from stablevoy.model.created_refund import CreatedRefund
from stablevoy.model.fields import Fields
from stablevoy.model.invoice_refunds import InvoiceRefunds
from stablevoy.model.refund import Refund

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
_IDEMPOTENCY_KEY = re.compile(r"[\x21-\x7e]{1,255}")
_DECIMAL = re.compile(r"(0|[1-9]\d*)(\.\d+)?")
_CURRENCY = re.compile(r"[A-Z]{3}")
_AMOUNT_MAX = 24
_ADDRESS_MAX = 64
_REASON_MAX = 200


class Refunds:
    """
    Refunds of paid invoices of the store the API key belongs to. An API key cannot move funds: create the refund here,
    send the buyer refund_url, and the merchant sends it from the payout wallet in the Stablevoy dashboard.
    refund.completed tells when the money arrived.
    """

    def __init__(self, transport: Transport) -> None:
        self._transport = transport

    def create(
        self,
        invoice_id: str,
        *,
        amount: str | None = None,
        currency: str | None = None,
        network: str | None = None,
        token: str | None = None,
        refund_address: str | None = None,
        reason: str | None = None,
        idempotency_key: str | None = None,
    ) -> CreatedRefund:
        """
        Creates a refund. Leave amount and currency out to refund everything still refundable; give both for a partial
        refund: amount is a plain decimal string such as "12.50" (never a float), currency "USD" or the currency the
        invoice was priced in. network and token (contract address) are needed only when the invoice was paid on more
        than one; refund_address when you already have the buyer's wallet (then no refund_url is made). reason: one line,
        never shown to the buyer.

        Pass your own id as the idempotency key (such as the order id and a counter): a retry with the same key returns
        the first refund, without refund_url, and only then does this library retry on its own.
        """
        _check_id(invoice_id, "An invoice id is a UUID")
        if idempotency_key is not None and not _IDEMPOTENCY_KEY.fullmatch(idempotency_key):
            raise ValueError(
                "The idempotency key must be 1 to 255 printable ASCII characters without spaces, such as your order id and a counter"
            )
        if (amount is None) != (currency is None):
            raise ValueError("amount and currency go together: give both, or neither for a full refund")
        body: dict[str, object] = {}
        if amount is not None:
            if not isinstance(amount, str) or len(amount) > _AMOUNT_MAX or not _DECIMAL.fullmatch(amount):
                raise ValueError(f'amount must be a plain decimal string such as "12.50", at most {_AMOUNT_MAX} characters')
            body["amount"] = amount
        if currency is not None:
            if not isinstance(currency, str) or not _CURRENCY.fullmatch(currency):
                raise ValueError('currency must be an ISO 4217 code such as "USD"')
            body["currency"] = currency
        for name, key, value in (
            ("network", "network", network),
            ("token", "token", token),
            ("refund_address", "refundAddress", refund_address),
        ):
            if value is None:
                continue
            if not isinstance(value, str) or not 1 <= len(value) <= _ADDRESS_MAX:
                raise ValueError(f"{name} must be 1 to {_ADDRESS_MAX} characters")
            body[key] = value
        if reason is not None:
            # The API counts UTF-16 units, as JavaScript does: a character outside the basic plane (an emoji) is two.
            if not isinstance(reason, str) or not 1 <= len(reason.encode("utf-16-le")) // 2 <= _REASON_MAX:
                raise ValueError(f"reason must be 1 to {_REASON_MAX} characters")
            body["reason"] = reason
        return CreatedRefund.from_fields(
            Fields.of(self._transport.post(f"/v1/invoices/{invoice_id}/refunds", body, idempotency_key), "refund")
        )

    def list(self, invoice_id: str) -> InvoiceRefunds:
        """Every refund of the invoice, oldest first, and what can still be refunded per network and token."""
        _check_id(invoice_id, "An invoice id is a UUID")
        return InvoiceRefunds.from_fields(Fields.of(self._transport.get(f"/v1/invoices/{invoice_id}/refunds"), "refunds"))

    def get(self, refund_id: str) -> Refund:
        _check_id(refund_id)
        return Refund.from_fields(Fields.of(self._transport.get(f"/v1/refunds/{refund_id}"), "refund"))

    def cancel(self, refund_id: str) -> Refund:
        """Withdraws a refund whose transfer was not seen yet; the amount can be refunded again (refund.cancelled)."""
        _check_id(refund_id)
        return Refund.from_fields(Fields.of(self._transport.post(f"/v1/refunds/{refund_id}/cancel", {}), "refund"))

    def new_link(self, refund_id: str) -> str:
        """A new buyer link for a refund that waits for the address; the previous link stops working."""
        _check_id(refund_id)
        return Fields.of(self._transport.post(f"/v1/refunds/{refund_id}/link", {}), "refund link").string("refundUrl")


def _check_id(value: str, what: str = "A refund id is a UUID") -> None:
    # Ids are UUIDs; anything else (such as "..") could make the request reach another path with your key.
    if not isinstance(value, str) or not _UUID.fullmatch(value):
        raise ValueError(f"{what}, like 7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")
