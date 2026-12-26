from __future__ import annotations

from urllib.parse import quote, urlsplit

from stablevoy.checkout.anchored_link import AnchoredLink
from stablevoy.checkout.payout_anchor import PayoutAnchor, is_evm_address
from stablevoy.errors.payout_mismatch_error import PayoutMismatchError
from stablevoy.errors.unexpected_response_error import UnexpectedResponseError
from stablevoy.model.created_invoice import CreatedInvoice
from stablevoy.model.deposit_address import DepositAddress
from stablevoy.model.invoice_fields import InvoiceFields
from stablevoy.webhook.webhook_event import WebhookEvent


class CheckoutLink:
    """
    Builds the payment link of a new invoice, or of the period invoice of a subscription event, with the shop's payout
    anchor. The link is built from the configured site and the invoice id, never taken from the answer as it is: a
    checkout_url of another site is refused, so a lying answer cannot send the buyer elsewhere. Networks whose wallet the
    anchor does not name, or on Tron whose address is not that wallet, are reported; with none left it raises.
    """

    def __init__(self, site_url: str = "https://stablevoy.com") -> None:
        origin = self._https_origin(site_url)
        # Only a bare origin: no path, query, fragment or user part, so the link cannot be bent to another place.
        if origin is None or origin != site_url.lower():
            raise ValueError("site_url must be a bare https origin such as https://stablevoy.com")
        self._site_url = origin

    @staticmethod
    def _https_origin(site_url: str) -> str | None:
        try:
            parts = urlsplit(site_url)
            port = parts.port
        except ValueError:
            return None
        if parts.scheme != "https" or not parts.hostname:
            return None
        return f"https://{parts.hostname}" + (f":{port}" if port is not None and port != 443 else "")

    def for_invoice(self, created: CreatedInvoice, anchor: PayoutAnchor) -> AnchoredLink:
        return self._build(created.invoice, created.checkout_url, anchor)

    def for_event(self, event: WebhookEvent, anchor: PayoutAnchor) -> AnchoredLink:
        """
        The link of the period invoice of subscription.invoice_created or subscription.past_due. An event without an invoice
        (another type, or a past_due whose invoice was refused) is refused.
        """
        if event.invoice is None or event.checkout_url is None:
            only = "only subscription.invoice_created and subscription.past_due with an invoice do"
            raise ValueError(f"The {event.type} event carries no invoice to pay; {only}")
        return self._build(event.invoice, event.checkout_url, anchor)

    def _build(self, invoice: InvoiceFields, checkout_url: str, anchor: PayoutAnchor) -> AnchoredLink:
        if not checkout_url.startswith(self._site_url + "/"):
            raise UnexpectedResponseError(f"The payment link of the answer is not on {self._site_url}; refusing to send the buyer there")
        addresses = invoice.deposit_addresses
        mismatched = [a for a in addresses if not (anchor.accepts(a.payout_address) and _leads_to_payout(a))]
        if addresses and len(mismatched) == len(addresses):
            wallets = ", ".join(f"{a.network}: {a.address if anchor.accepts(a.payout_address) else a.payout_address}" for a in mismatched)
            message = f"No network of the invoice pays to a wallet the shop confirmed ({anchor.fragment()}); the invoice pays to {wallets}"
            raise PayoutMismatchError(message)
        url = f"{self._site_url}/pay/?i={quote(invoice.id, safe='')}#{anchor.fragment()}"
        return AnchoredLink(url, tuple(a.network for a in mismatched))


def _leads_to_payout(deposit: DepositAddress) -> bool:
    """
    Only an EVM network has a deposit address of its own, a contract that pays out to payout_address. On Tron the buyer pays
    the payout wallet itself, so any other address there is not the merchant's, whatever payout_address says.
    """
    return (is_evm_address(deposit.address) and is_evm_address(deposit.payout_address)) or deposit.address == deposit.payout_address
