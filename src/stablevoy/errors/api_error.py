from __future__ import annotations

from stablevoy.errors.problem_issue import ProblemIssue
from stablevoy.errors.stablevoy_error import StablevoyError


class ApiError(StablevoyError):
    """
    The API answered with an error: an RFC 7807 problem document with a stable code, a readable detail and a link to the
    code's entry in the error catalog (https://stablevoy.com/docs/api/errors/).
    """

    PAYOUT_ADDRESS_NOT_SET = "payout_address_not_set"
    """No enabled network of the store has a payout wallet; Store.can_accept_payments() tells it in advance."""

    PAYOUT_ADDRESS_UNACKNOWLEDGED = "payout_address_unacknowledged"
    """
    The EVM payout wallet is not confirmed in the dashboard (or changed since) and the store has no other network to
    offer; Store.evm_payout_needs_review() and Store.can_accept_payments() tell it in advance.
    """

    INVOICE_NOT_CANCELLABLE = "invoice_not_cancellable"
    """invoices.cancel() on an invoice that already has a payment seen on chain, or is paid, expired, underpaid or on hold."""

    INVALID_INVOICE_LIFETIME = "invalid_invoice_lifetime"
    """expires_in_minutes is outside the bounds platform.limits() gives (15 to 10080 minutes)."""

    OPEN_INVOICE_LIMIT_REACHED = "open_invoice_limit_reached"
    """The store already has as many invoices awaiting payment as platform.limits() allows: cancel unused ones or let them expire."""

    EXCHANGE_RATE_UNAVAILABLE = "exchange_rate_unavailable"
    """
    No usable rate for the invoice currency right now: the market rate is missing or too old and the store has no own
    rate. Retry later or price in USD.
    """

    CURRENCY_NOT_SUPPORTED = "currency_not_supported"
    """The currency is not one of currencies.for_store(): neither listed nor added by the store in the dashboard."""

    INVALID_INVOICE_FILTER = "invalid_invoice_filter"
    """A list or summary filter the API refuses, such as a summary range longer than 92 days or one that ends before it starts."""

    WEBHOOK_NOT_CONFIGURED = "webhook_not_configured"
    """stores.send_test_webhook() for a store without a webhook URL."""

    def __init__(
        self,
        *,
        status: int,
        code: str,
        detail: str,
        type: str | None,
        issues: tuple[ProblemIssue, ...],
        retry_after_seconds: int | None,
        limit_usd_cents: int | None = None,
    ) -> None:
        super().__init__(f"{detail} (HTTP {status}, {code})")
        self.status = status
        self.code = code
        self.detail = detail
        self.type = type
        self.issues = issues
        self.retry_after_seconds = retry_after_seconds
        self.limit_usd_cents = limit_usd_cents
        """For an amount refused by a limit (amount_below_minimum, amount_above_store_limit, ...): that limit in US cents."""
