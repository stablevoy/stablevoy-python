from stablevoy.http.transport import Transport
from stablevoy.model.currency import Currency
from stablevoy.model.fields import Fields
from stablevoy.resources.check_uuid import check_uuid


class Currencies:
    """Currencies an invoice can be priced in, and their exchange rates. Read only: a store's own rate is set in the dashboard."""

    def __init__(self, transport: Transport) -> None:
        self._transport = transport

    def list(self) -> tuple[Currency, ...]:
        """Every supported currency with the market rate in use (ECB reference rates, checked against Coinbase)."""
        return _parse(self._transport.get("/v1/currencies"))

    def for_store(self, store_id: str) -> tuple[Currency, ...]:
        """
        The same list for one store (the key's own store), with its own fixed rates and the rate an invoice of the store
        would use now. effective None: an invoice in that currency is refused right now.
        """
        check_uuid(store_id, "A store id is a UUID")
        return _parse(self._transport.get(f"/v1/stores/{store_id}/currencies"))


def _parse(data: object) -> tuple[Currency, ...]:
    return Fields.list_of(data, "currencies", Currency.from_fields)
