# Stablevoy Python SDK

[![CI](https://github.com/stablevoy/stablevoy-python/actions/workflows/ci.yml/badge.svg)](https://github.com/stablevoy/stablevoy-python/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/stablevoy)](https://pypi.org/project/stablevoy/)

Python client for [Stablevoy](https://stablevoy.com), the non-custodial gateway for USDT and USDC payments. Customers pay on chain and the money goes straight to your own wallet: USDC on Base, USDC and USDT on Arbitrum, Optimism, Polygon, BNB Chain and Avalanche, and USDT (TRC20) on Tron with no fee.

The library creates invoices, reads them, and verifies the signed webhooks that tell your shop an order is paid. It has no dependencies, needs Python 3.11 or newer and is fully typed.

## Install

```bash
pip install stablevoy
```

## Create an invoice and send the buyer to pay

Create an API key for your store in the [Stablevoy dashboard](https://stablevoy.com/app/).

```python
import os

from stablevoy import Stablevoy

stablevoy = Stablevoy.create(os.environ["STABLEVOY_API_KEY"])

created = stablevoy.invoices.create(
    2599,  # $25.99 in US cents
    external_reference="order-1042",  # your order id, sent back in webhooks
    return_url="https://shop.example/orders/1042",
    idempotency_key="order-1042",  # a retry returns the same invoice, never a second one
)

# Send the buyer to created.checkout_url
```

The buyer has the store's payment window to pay, or the platform default when the store sets none (`stablevoy.platform.limits()` gives it and the bounds). Pass `expires_in_minutes` (15 to 10080, that is 7 days) to set it for one invoice, for example a day or more for an invoice you send by email.

Read an invoice with `stablevoy.invoices.get(invoice_id)`, or walk them all:

```python
for invoice in stablevoy.invoices.all(status="paid"):
    print(invoice.external_reference, invoice.amount_usd_cents)
```

Narrow the list by source, created days (UTC, both ends included) or a search by invoice id or the start of your order reference. Each invoice says where it came from:

```python
from stablevoy import InvoiceSource

for invoice in stablevoy.invoices.all(source=InvoiceSource.PAYMENT_LINK, created_from="2026-11-01", created_to="2026-11-30"):
    print(invoice.id, invoice.source.kind)
```

## Confirm the payout wallet in the payment link

Put the payout wallets your shop confirmed into the payment link, and the Stablevoy payment page refuses any other wallet, even one a compromised server would name. Save the wallets when the merchant confirms them in your shop; never take them from an API answer or a webhook.

```python
from stablevoy import CheckoutLink, PayoutAnchor, PayoutMismatchError

anchor = PayoutAnchor(evm=confirmed_evm_wallet, tron=confirmed_tron_wallet)
try:
    link = CheckoutLink().for_invoice(created, anchor)
    if link.mismatched_networks:
        ...  # The payout wallet changed for these networks: ask the merchant to confirm the new one.
    # Send the buyer to link.url
except PayoutMismatchError:
    ...  # No network pays to a confirmed wallet: do not send the buyer, tell the merchant.
```

When the merchant changes a payout wallet, every store using it gets a `store.payout_changed` webhook: show the merchant the new wallet and save it only after they confirm it in your shop.

## Prices in your own currency

A shop that prices in EUR, GBP, JPY or another supported currency sends the price as it is, in the smallest unit of the currency, instead of the US cents:

```python
created = stablevoy.invoices.create(amount=4999, currency="EUR", external_reference="order-1043")  # 49.99 EUR

created.invoice.amount_usd_cents  # the price converted once, at creation, rounded up to the cent
created.invoice.pricing  # InvoicePricing: currency, amount, exponent, usd_per_unit "1.0992", rate_source "ecb", rate_at
```

The buyer pays USDC or USDT for `amount_usd_cents`; the rate is kept with the invoice and sent in every webhook. `pricing` is None on an invoice priced in USD. `stablevoy.currencies.list()` gives the supported currencies with their exponent and the market rate (ECB reference rates, checked against Coinbase); `stablevoy.currencies.for_store(store_id)` adds the store's own fixed rates, set in the dashboard, and `effective`, the rate an invoice would use now. With no usable rate the API refuses the invoice with `ApiError.EXCHANGE_RATE_UNAVAILABLE`.

A currency that is not in the list, such as the coins of a game or TZS, is added by the store in the dashboard (Settings, Invoices) with its code, decimals and price in US dollars. After that its code works like any other, in invoices, subscriptions and refunds:

```python
stablevoy.invoices.create(amount=500, currency="COINS", external_reference="order-1044")  # 500 COINS at 0.01 USD is 5.00 USD
```

`currencies.for_store(store_id)` returns it with `custom` True and the `name` the store gave it. A code the store has not added is refused with `ApiError.CURRENCY_NOT_SUPPORTED`.

To check a cart total against the store's invoice range before creating the invoice, convert it the way the API does:

```python
eur = next((c for c in stablevoy.currencies.for_store(store_id) if c.code == "EUR"), None)
cents = None if eur is None else eur.estimate_usd_cents(4999)
if cents is None or not store.invoice_range.contains(cents):
    pass  # No usable rate now, or outside the amounts the store accepts: hide the payment method for this order.
```

`estimate_usd_cents()` uses integer math and rounds up to the cent, so at the rate in `effective` it gives the API's amount exactly; it returns None when `effective` is None. The API still converts the real price when it creates the invoice, and the rate may have moved by then.

## Subscriptions

A subscription bills a fixed price every period by invoice: when a period starts the API creates its invoice and sends `subscription.invoice_created`, and your shop sends the buyer the payment link. Nothing is taken from the buyer's wallet on its own. The price is in USD cents or, as for invoices, `amount` with `currency`, converted when each period invoice is created.

```python
from stablevoy import CheckoutLink, SubscriptionInterval

created = stablevoy.subscriptions.create(
    1999,
    interval=SubscriptionInterval.MONTH,
    external_reference="customer-77-gold",
    idempotency_key=f"subscription-order-{order_id}",
)
if created.invoice is not None:
    # A subscription that starts now carries its first invoice, which gets no subscription.invoice_created event.
    link = CheckoutLink().for_invoice(created.invoice, anchor)
```

Take the idempotency key from the order that started this subscription, not from the customer: a key used before returns the subscription it made, also a cancelled one, so a customer who comes back would get no new one.

Also `interval_count` (every 2 weeks), `starts_at` (a later start, up to a year ahead, as a datetime with a time zone; the first invoice then comes with the event), `ends_after` (a number of periods) or `ends_at`, `payment_window_minutes` (how long each period invoice stays payable, shorter than one period) and `return_url`. Read one with `stablevoy.subscriptions.get(subscription_id)`, which gives the subscription and its last 24 `periods` with their invoices, or walk them with `stablevoy.subscriptions.all(status=..., external_reference=..., created_from=...)`.

When a period goes unpaid (its invoice expired, or no invoice could be made within 24 hours) the subscription becomes `past_due` and the API makes a second invoice for that period. Paid in time, it is `active` again; otherwise it is cancelled with `cancel_reason` `payment_failed`. The events all carry `event.subscription`:

- `subscription.invoice_created` and `subscription.past_due`: the period invoice in `event.invoice` and its `event.checkout_url`; build the link with `CheckoutLink().for_event(event, anchor)`. A `past_due` whose invoice could not be made has `event.invoice` None and the reason in `event.failure`.
- `subscription.invoice_failed`: the invoice of a period could not be made; `event.failure` has the `reason`, `message`, `next_attempt_at` and `gives_up_at`.
- `subscription.recovered` (paid while past due), `subscription.cancelled` and `subscription.ended` (the last period is over).

```python
from stablevoy import SubscriptionEventType

if event.type in (SubscriptionEventType.INVOICE_CREATED, SubscriptionEventType.PAST_DUE) and event.invoice is not None:
    link = CheckoutLink().for_event(event, anchor)
    # Send link.url to the customer event.subscription.external_reference.
```

Payments of period invoices come as the usual `invoice.*` events; their `invoice.source` has `kind` `subscription`, the `subscription_id`, `period_index` and `period_attempt` (1, or 2 for the past-due invoice).

Cancelling needs an explicit choice, there is no default:

```python
stablevoy.subscriptions.cancel(subscription_id, at_period_end=True)  # no further period; the current invoice can still be paid
stablevoy.subscriptions.cancel(subscription_id, at_period_end=False)  # now, with its open invoices
```

The API refuses with these codes in `ApiError.code`: `subscription_not_cancellable` (already cancelled or ended), `invalid_interval`, `invalid_subscription_start`, `invalid_subscription_end`, `invalid_payment_window`, `invalid_price` and `subscriptions_unavailable_with_plugin` (the store is connected to a WooCommerce, Easy Digital Downloads or WHMCS plugin, which does not handle subscriptions yet: use a separate store whose webhooks go to your own code).

## Cancel an unpaid invoice

When the order is cancelled before the buyer pays, cancel its invoice. The payment page then tells the buyer not to pay, and the webhook `invoice.cancelled` is sent. Cancelling it again returns it unchanged.

```python
from stablevoy import ApiError

try:
    invoice = stablevoy.invoices.cancel(invoice_id)
except ApiError as error:
    if error.code != ApiError.INVOICE_NOT_CANCELLABLE:
        raise
    # A payment has already been seen on chain: fulfil or refund the order instead.
```

Money that still arrives after a cancel reaches your payout wallet as always and makes the invoice `paid_late`.

A store can have up to 1,000 invoices awaiting payment at once; over that `invoices.create()` fails with `ApiError.OPEN_INVOICE_LIMIT_REACHED`, so cancel the ones you no longer need. `stablevoy.platform.limits()` gives this and the other per-store limits.

## Refund a payment

Refund an invoice in full or in part. Stablevoy never holds the money, so a refund is a request: the buyer names a wallet on a refund page (or you pass one you already know), and you send the stablecoins from your payout wallet. Stablevoy sees the transfer on chain and marks the refund completed.

```python
from stablevoy import RefundStatus

# The idempotency key makes a retried request return the same refund instead of a second one.
created = stablevoy.refunds.create(
    invoice_id,
    amount="12.50",
    currency="EUR",
    reason="Out of stock",
    idempotency_key=f"order-{order_id}-refund-1",
)
# Send refund_url to the buyer. It is shown only in this answer: None when you passed refund_address
# and on a repeated request with the same key (make a new one with refunds.new_link()).
print(created.refund.status == RefundStatus.AWAITING_ADDRESS, created.refund_url)
```

With no amount the whole confirmed amount is refunded. `amount` (a decimal string, never a float) and `currency` go together; `network`, `token` and `refund_address` pick the payment and the wallet when you know them.

`refunds.list(invoice_id)` gives the refunds of an invoice and, per network and token, what is still left to refund. `refunds.get(id)` reads one, `refunds.cancel(id)` withdraws one whose transfer was not seen yet, so the amount can be refunded again, and `refunds.new_link(id)` makes a new buyer link when the old one was lost. A refund also tells which wallets paid the invoice (`paid_from`: compare them with `refund_address` before you send), when the buyer link was last replaced and by which key (`link_replacement`), and the last transaction sent from the dashboard (`sent`, which may still fail; `transfer` is the one that counts). An invoice also carries `refunded_amount` and `fully_refunded`.

The webhooks `refund.address_provided`, `refund.completed` and `refund.cancelled` carry the refund in `event.refund`; `event.invoice` is None for them, read it with `invoices.get(event.refund.invoice_id)` when you need it. `RefundEventType.is_refund_event(event.type)` tells them apart.

## Export to CSV

Download the transactions or the invoices of a period of UTC days (both ends included, at most 366 days) as CSV for accounting:

```python
from pathlib import Path

csv = stablevoy.exports.transactions(created_from="2026-11-01", created_to="2026-11-30")
# The string has no byte order mark; utf-8-sig adds one so Excel opens the file as UTF-8.
Path("stablevoy-2026-11.csv").write_text(csv, encoding="utf-8-sig", newline="")

paid = stablevoy.exports.invoices(created_from="2026-11-01", created_to="2026-11-30", status="paid")
```

The transactions file has one row per confirmed payment and per completed refund, with fees and transaction hashes. The invoices file has one row per invoice and takes the same `status` and `source` filters as `invoices.list()`.

## Totals for a period

Count the invoices of a period and add up what they brought, instead of walking the list. Pass a ready-made period or your own UTC days; one request covers at most 92 days, so ask for a year in four parts.

```python
from stablevoy import SummaryPeriod

week = stablevoy.invoices.summary(period=SummaryPeriod.LAST_7_DAYS)
print(week.invoice_count, week.invoices_by_status["paid"], week.invoiced_usd_cents, week.received_usd_micros)
for total in week.by_network:
    print(total.network, total.token, total.received_usd_micros)

october = stablevoy.invoices.summary(created_from="2026-10-01", created_to="2026-10-31")
```

`invoiced_usd_cents` leaves out cancelled and expired invoices. `received_usd_micros` (millionths of a dollar, as a string) counts the confirmed payments that passed sanctions screening.

## Where buyers stop on the payment page

The payment page and the widget note which steps the buyer of an invoice reached, once per invoice and without anything about the buyer (no IP address, cookie, device or wallet). The funnel counts them for the invoices created in a range, with the same periods as the summary; the trail lists the steps of one invoice.

```python
from stablevoy import CheckoutStep, SummaryPeriod

funnel = stablevoy.stores.checkout_funnel(period=SummaryPeriod.LAST_30_DAYS)
print(funnel.invoices, funnel.steps[CheckoutStep.OPENED], funnel.steps[CheckoutStep.TX_SENT], funnel.detected, funnel.paid)
print(funnel.opened_on["page"], funnel.opened_on["widget"])

trail = stablevoy.invoices.checkout_trail(invoice.id)
for step in trail.steps:
    print(step.at.isoformat(), step.step, step.surface or step.reason or "")
```

`reason`, `network` and `connection` tell what went wrong in a wallet: on `wallet_failed` the reason (`WalletFailureReason`), the network the buyer was paying on and how the wallet was connected (`WalletConnection`); on `tx_failed`, a transaction that failed on the network, the network and the connection. They are None on every other step and when the payment page did not report them.

Steps, reasons and connections come as strings, so a value added to the API later reaches you by its name; `CheckoutStep` and the two classes above hold the known ones. A buyer who pays from another device or by hand may skip page steps, so read the numbers as a guide, not as a count of visits.

## Unmatched transfers

On Tron the buyer pays your own wallet and the last digits of the amount pick the invoice. A transfer whose amount matched no invoice, usually from an exchange that took its fee out of it, is listed here. Attach it to an invoice in the Stablevoy dashboard; an API key can only read the list.

```python
for transfer in stablevoy.unmatched_transfers.list():
    print(transfer.amount_usd_micros, transfer.from_address, transfer.explorer_tx_url + transfer.tx_hash.removeprefix("0x"))
```

Several of your stores can pay out to the same wallet, so each transfer has `shared_with_stores`: how many active stores offer this network and use that wallet. 1 means it is certainly this store's, more means it may belong to any of that many of your stores.

## Check the store before going live

Invoices need a payout wallet for at least one network the store accepts; without one every invoice is refused with `payout_address_not_set`. An EVM payout wallet that is a smart contract wallet or an EIP-7702 delegation must be confirmed in the dashboard, and confirmed again when it changes; until then new invoices leave out the EVM networks, and a store with nothing else is refused with `payout_address_unacknowledged`. Read the store of the key to find out in advance, and tell the merchant about networks buyers will not be offered:

```python
store = stablevoy.stores.current()
if not store.can_accept_payments():
    ...  # Hide the payment method: set the payout address in the Stablevoy dashboard first.
if store.networks_without_payout:
    ...  # These enabled networks have no payout wallet, so buyers do not see them.
if store.evm_payout_needs_review():
    ...  # The EVM payout wallet is not confirmed: store.evm_networks_blocked are not offered until the merchant reviews it in the dashboard.
if not store.invoice_range.contains(order_total_usd_cents):
    ...  # Outside the amounts this store accepts now: hide the payment method for this order.
```

`store.invoice_range` is the range that applies to the store now: the account bounds (the platform ones, or a higher or lower cap set for the account on request) narrowed by the store minimum and maximum. Use it instead of computing a range from `platform.limits()`.

`store.underpayment_tolerance` tells how much less than the amount due the store's new EVM invoices accept (`percent_bps` and `max_usd_cents`, the smaller applies; both 0 means the exact amount). The merchant sets it in the dashboard; Tron invoices always need the exact amount. A paid invoice accepted below its amount carries the difference in `invoice.shortfall_usd_cents` (0 when paid in full).

## Connect a shop in one click

A shop integration can get its API key and webhook secret without the merchant copying them: it sends the merchant to the Stablevoy dashboard with a PKCE challenge, gets a code back on its callback URL and redeems it. This call needs no API key, since the shop has none yet. The code works once, so the call is never retried.

```python
from stablevoy import StablevoyConnect

connected = StablevoyConnect.create().exchange(code=code, code_verifier=code_verifier, site="https://shop.example.com")
# Store connected.api_key and connected.webhook_secret; connected.store_name is the store the merchant chose.
```

The answer holds the key and the secret in plain text. Its `repr()` does not show them, `dataclasses.asdict()` does, so never log it that way.

When the merchant disconnects the shop, give the key up so it stops working at once. A key that is already revoked raises `AuthenticationError`, which for a disconnect means the same:

```python
stablevoy.stores.revoke_current_key()
```

## Verify webhooks

Stablevoy posts an event to your webhook URL when an invoice is paid, overpaid, underpaid, expired, paid late or put on hold. One more, `invoice.payment_flagged`, comes when a later transfer to an invoice that is already paid is flagged by sanctions screening: the invoice keeps its paid status, so this event is not a new payment; the flagged transfer is in `event.data["payment"]`. Another, `store.payout_attention`, comes when the EVM payout wallet this store uses (its own or the account's) becomes unconfirmed and again when it is fine: it carries no invoice, `event.data["payout"]` has the new `status`, its `source` (`store` or `account`), the `blockedNetworks` and a `dashboardUrl`; read `stablevoy.stores.current()` again for the current state. Two more carry no invoice either: `api_key.leaked` when GitHub found an API key of the store in public code (the key is already revoked: connect again or create a new key) and `webhook_secret.leaked` for the webhook signing secret (rotate it in the dashboard). The `subscription.*` events are described under [Subscriptions](#subscriptions). Check the signature before you trust it, using the signing secret shown when you set the webhook in the dashboard. Pass the raw body, exactly as received.

Flask:

```python
from flask import Flask, request

from stablevoy import SignatureError, WebhookVerifier

verifier = WebhookVerifier.create(os.environ["STABLEVOY_WEBHOOK_SECRET"])
app = Flask(__name__)


@app.post("/stablevoy/webhook")
def stablevoy_webhook():
    try:
        event = verifier.verify(request.get_data(), request.headers.get("X-Stablevoy-Signature"))
    except SignatureError:
        return "", 401
    if event.invoice is not None and event.invoice.is_paid():
        # db is your database connection; save what you give in the same transaction.
        with db:
            order = db.execute(
                "UPDATE orders SET status = 'paid' WHERE invoice_id = ? AND amount_usd_cents = ? AND status = 'waiting'",
                (event.invoice.id, event.invoice.amount_usd_cents),
            )
            if order.rowcount == 1:
                ...  # give the goods
            else:
                ...  # done before, or the amount differs: log it
    return "", 200
```

Answer 401 when the check fails. A 400 works too, Stablevoy retries both the same way, but with a 401 the delivery log shows at once that the signature was refused.

Give the goods once per invoice, not once per event. One invoice can send several events with a paid status, each with its own `event.id`: a buyer who sends more after `invoice.paid` causes `invoice.overpaid`, and `invoice.payment_flagged` reports a transfer to an invoice that keeps its paid status. They can also arrive out of order. `event.id` only recognises a repeated delivery. Save the `id` and `amount_usd_cents` of the invoice with the order when you create it and compare both here; never find the order by `external_reference` alone, which is free text and not unique. `is_paid()` is also true for `paid_late`, when the money came after the invoice had ended: decide yourself whether to deliver or refund.

Django: `verifier.verify(request.body, request.headers.get("X-Stablevoy-Signature"))`. FastAPI: `verifier.verify(await request.body(), request.headers.get("X-Stablevoy-Signature"))`.

An endpoint that keeps failing is paused: after 10 failed attempts `store.webhook_health.status` is `WebhookHealth.FAILING` and `pauses_at` says when it will be paused; after 24 hours of failures it is `WebhookHealth.PAUSED` and new events wait up to 30 days. The merchant resumes it in the dashboard. Show it in your settings page so the merchant sees it before orders go unconfirmed:

```python
from stablevoy import WebhookHealth

health = stablevoy.stores.current().webhook_health
if health is not None and health.status == WebhookHealth.PAUSED:
    # Webhooks are paused: tell the merchant to fix the endpoint and resume it in the Stablevoy dashboard.
    ...
```

Check that events reach your server, for example after a connect or a move to another hosting. A firewall, a security plugin or country blocking can refuse them before your code runs, and only a test shows it. Send a test event, wait a few seconds and read what your endpoint answered (10 test events an hour per store):

```python
from stablevoy import WebhookEventRecord

store = stablevoy.stores.current()
event_id = stablevoy.stores.send_test_webhook(store.id)

# A few seconds later:
event = stablevoy.stores.webhook_event(store.id, event_id)
if event.delivery_status != WebhookEventRecord.DELIVERED and event.attempts > 0:
    print(event.last_error)  # for example "Endpoint answered HTTP 403"
```

## Check a pasted key

API keys are `svk_live_...` or `svk_test_...` and webhook signing secrets `svwhsec_...`; both end in a checksum. Keys made before this format (`sk_live_`, `sk_test_`, `whsec_`) keep working.

```python
from stablevoy import KeyCheck, check_api_key

if check_api_key(value) is KeyCheck.MISTYPED:
    print("A character is wrong or missing: copy the key again from the dashboard.")
```

`check_api_key` and `check_webhook_secret` answer `OK`, `MISTYPED` or `NOT_A_KEY`, without any request.

## Errors and retries

Every error extends `StablevoyError`. API errors are `ApiError` with the HTTP `status`, a stable `code`, a readable `detail` and a link to the [error catalog](https://stablevoy.com/docs/api/errors/); the ones you may want to handle on their own are `AuthenticationError`, `ValidationError` (with `issues`), `NotFoundError`, `RateLimitedError` and `MaintenanceError`. `TransportError` means no answer at all.

Reads, and creates that carry an idempotency key, are retried on rate limits, maintenance, gateway errors while the API restarts (502, 504, 520 to 524) and failed connections, at most twice and only for waits of up to 10 seconds. Anything longer reaches you with `retry_after_seconds`, so a request never hangs. Every request times out after 30 seconds. An answer over 16 MiB, or an export over 256 MiB, is refused with `UnexpectedResponseError`.

```python
from stablevoy import RetryPolicy, Stablevoy

stablevoy = Stablevoy.create(api_key, retries=RetryPolicy(max_retries=3, max_wait_seconds=30), timeout_seconds=10)
```

## Questions and bugs

Ask questions in [GitHub Discussions](https://github.com/orgs/stablevoy/discussions/categories/sdks), category SDKs. Open an issue in this repository for a bug, with the version and the smallest example that shows it. Never paste a key, not even a test one.

## Links

- [API reference](https://stablevoy.com/docs/api/)
- [Docs](https://stablevoy.com/docs/)
- [PHP SDK](https://github.com/stablevoy/stablevoy-php), [Node.js SDK](https://github.com/stablevoy/stablevoy-node)
- [WooCommerce plugin](https://wordpress.org/plugins/stablevoy-for-woocommerce/)

## License

MIT
