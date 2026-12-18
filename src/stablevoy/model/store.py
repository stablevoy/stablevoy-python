from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar

from stablevoy.model.fields import Fields
from stablevoy.model.invoice_range import InvoiceRange
from stablevoy.model.payout_addresses import PayoutAddresses
from stablevoy.model.payout_sources import PayoutSources
from stablevoy.model.underpayment_tolerance import UnderpaymentTolerance
from stablevoy.model.webhook_health import WebhookHealth


@dataclass(frozen=True)
class Store:
    """The store the API key belongs to."""

    EVM_PAYOUT_PLAIN: ClassVar[str] = "plain"
    EVM_PAYOUT_ACKNOWLEDGED: ClassVar[str] = "acknowledged"
    EVM_PAYOUT_UNACKNOWLEDGED: ClassVar[str] = "unacknowledged"
    EVM_PAYOUT_UNCHECKED: ClassVar[str] = "unchecked"

    id: str
    name: str
    status: str
    enabled_networks: tuple[str, ...]
    min_invoice_usd_cents: int | None
    max_invoice_usd_cents: int | None
    webhook_url: str | None
    website_url: str | None
    default_return_url: str | None
    created_at: datetime
    networks_without_payout: tuple[str, ...]
    """
    Enabled networks with no payout wallet for their family (EVM or Tron), neither the store's own nor the account's:
    buyers are not offered them.
    """
    connected_platform: str | None
    """The plugin connected to the store in one click (woocommerce, edd, whmcs), or None."""
    evm_payout_status: str | None
    """
    The EVM payout wallet this store uses (its own or the account's) as last read on every EVM network: plain (a regular
    wallet), acknowledged (a smart contract
    wallet or EIP-7702 delegation the merchant confirmed), unacknowledged (not confirmed, or changed since: the EVM
    networks are left out of new invoices until the merchant reviews it in the dashboard), unchecked (not read yet), or
    None when the store has no EVM payout wallet.
    """
    evm_networks_blocked: tuple[str, ...]
    """Enabled EVM networks new invoices leave out because evm_payout_status is unacknowledged; empty otherwise."""
    payout_addresses: PayoutAddresses
    """The payout wallets this store's new invoices use per network family: the store's own, else the account's."""
    invoice_lifetime_minutes: int | None
    """
    The store's payment window: how long its invoices can be paid, in minutes, when the request names none; None means
    the platform default.
    """
    payout_sources: PayoutSources
    """Where each payout wallet comes from: PayoutSources.STORE or PayoutSources.ACCOUNT, None without one."""
    account_payout_addresses: PayoutAddresses
    """The account's payout wallets, also when the store uses its own."""
    archived_at: datetime | None
    """When the store was archived; None while it is not. The keys of an archived store are revoked."""
    webhook_health: WebhookHealth | None
    """State of the webhook endpoint (failing, paused); None when the store has no webhook URL. Resumed only in the dashboard."""
    invoice_range: InvoiceRange
    """The amounts an invoice of this store may have now; offer the payment method only inside it."""
    underpayment_tolerance: UnderpaymentTolerance | None = None
    """How much less than the amount due new EVM invoices accept. None from an API older than December 2026."""

    def can_accept_payments(self) -> bool:
        """
        False when no enabled network can be paid: none has a payout wallet (invoices are refused with
        payout_address_not_set), or the only ones left are EVM networks blocked by an unconfirmed EVM payout wallet
        (payout_address_unacknowledged). Check it before offering the payment method, and show the merchant
        networks_without_payout and evm_networks_blocked when they are not empty.
        """
        return any(key not in self.networks_without_payout and key not in self.evm_networks_blocked for key in self.enabled_networks)

    def evm_payout_needs_review(self) -> bool:
        """
        True while the EVM payout wallet is not confirmed in the Stablevoy dashboard: show the merchant
        evm_networks_blocked and send them to the dashboard. A store.payout_attention webhook tells when this changes.
        """
        return self.evm_payout_status == self.EVM_PAYOUT_UNACKNOWLEDGED

    @classmethod
    def from_fields(cls, f: Fields) -> Store:
        return cls(
            f.string("id"),
            f.string("name"),
            f.string("status"),
            f.strings("enabledNetworks"),
            f.nullable_integer("minInvoiceUsdCents"),
            f.nullable_integer("maxInvoiceUsdCents"),
            f.nullable_string("webhookUrl"),
            f.nullable_string("websiteUrl"),
            f.nullable_string("defaultReturnUrl"),
            f.date("createdAt"),
            f.strings("networksWithoutPayout"),
            f.nullable_string("connectedPlatform"),
            f.nullable_string("evmPayoutStatus"),
            f.strings("evmNetworksBlocked"),
            PayoutAddresses.from_fields(f.child("payoutAddresses")),
            f.nullable_integer("invoiceLifetimeMinutes"),
            PayoutSources.from_fields(f.child("payoutSources")),
            PayoutAddresses.from_fields(f.child("accountPayoutAddresses")),
            f.nullable_date("archivedAt"),
            _webhook_health(f.nullable_child("webhookHealth")),
            InvoiceRange.from_fields(f.child("invoiceRange")),
            UnderpaymentTolerance.from_fields(f.child("underpaymentTolerance")) if "underpaymentTolerance" in f.raw() else None,
        )


def _webhook_health(f: Fields | None) -> WebhookHealth | None:
    return None if f is None else WebhookHealth.from_fields(f)
