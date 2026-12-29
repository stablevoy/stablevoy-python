# Changelog

## 2.4.1

- The webhook examples in the README answer 401 to a request that fails the signature check, the code the WooCommerce and Easy Digital Downloads plugins use. A 400 works too, so an endpoint that answers 400 needs no change.
- The code of the package is unchanged. Dev dependencies unchanged; not taken: coverage 7.18.1 (released less than 3 days ago).

## 2.4.0

- `stores.send_test_webhook(store_id)` sends a test event to your webhook URL and returns its id, and `stores.webhook_event(store_id, event_id)` returns the event with every delivery attempt: the HTTP status your endpoint answered, the error and the time it took (`WebhookEventRecord`, `WebhookDeliveryAttempt`). With the API key of the store, so a shop can check by itself that events reach it.
- `ApiError.WEBHOOK_NOT_CONFIGURED`: the store has no webhook URL to test.
- An id that is not text is refused by every method with a `ValueError`, before a request. Only the refund methods checked the type; the others failed with a `TypeError`.
- The bundled OpenAPI snapshot is refreshed.
- Dev dependencies: tomlkit 0.15.3 (needed by hatchling). Not taken: coverage 7.18.1 (released less than 3 days ago). The package itself still has no runtime dependencies.

## 2.3.0

Security fixes and new refund fields. Updating is recommended for every shop.

- Read this if your webhook handler adds a balance or sends a key: one invoice can send several events with a paid status (`invoice.paid`, then `invoice.overpaid` when the buyer sends more, and `invoice.payment_flagged`), each with its own `event.id`. Give the goods once per `event.invoice.id`, not once per event. The README example and the docstring of `WebhookEvent` say so and show how.
- `CheckoutLink` reports a Tron network as mismatched when its address is not the payout wallet itself, and raises `PayoutMismatchError` when no other network is left. On Tron the buyer pays that wallet directly, so another address there is never right.
- An answer cut off by the timeout, or whose connection broke inside the headers, is a `TransportError`, and is retried where a repeat is safe. Without `Content-Length` it was taken for a complete answer.
- The errors a `TransportError` is chained to no longer carry their tracebacks. The frames held the request with the API key, so an error tracker that stores local variables could store the key.
- The client and `WebhookVerifier` refuse `pickle` with a `TypeError`: the API key or the webhook secret would end up in a cache or a queue. Copying them keeps working.
- An export without its header row is refused with `UnexpectedResponseError` instead of being returned as an empty string.
- Answers and events are read by one strict rule, the same in the Node, PHP and Python SDKs: JSON is UTF-8 without `NaN` and `Infinity`, counts and amounts are whole and not negative, a date has seconds and a time zone, and a signature in the webhook header is exactly 64 hex characters.
- An answer over 16 MiB is refused. Exports keep their limit of 256 MiB.
- `created_from` and `created_to` with a day that does not exist, such as 2026-02-31, are refused before a request.
- `Refund` gains `paid_from`, `link_replacement` and `sent`, the last fields with None as the default, with the classes `RefundLinkReplacement` and `RefundSending`. They are None in a webhook event recorded before the API sent them.
- Dev dependencies are installed from a full list with hashes, so a release is built only with the reviewed files. The package itself still has no runtime dependencies.

## 2.2.2

- `check_api_key()` and `check_webhook_secret()` answer `KeyCheck.MISTYPED` for an older key or secret (`sk_live_`, `sk_test_`, `whsec_`) with a space, a line break or a character outside printable ASCII inside. They answered `KeyCheck.OK`, although the client and the webhook verifier refuse such a value.

## 2.2.1

Security fixes. Updating is recommended for every shop; no code has to change.

- An API key or a webhook secret that is blank, or that has a space, a line break or a character outside printable ASCII, is refused when the client or the verifier is built, and the message never repeats the value. A blank webhook secret used to be accepted. Spaces and line breaks around the value are dropped, so a key read from a file works.
- An API key with a line break no longer ends up in the text of an exception.
- `repr()` of `ConnectedStore` no longer shows the API key and the webhook secret.
- JSON nested too deeply to read is a `StablevoyError` like any other broken answer or event.
- An error answer cut short by a broken connection is a `TransportError`, like any other cut answer.
- An answer over 256 MiB is refused with `UnexpectedResponseError` instead of being read whole.
- Dev dependencies unchanged, they are the current releases. The package itself still has no runtime dependencies.

## 2.2.0

- A store can add its own currency in the dashboard (game coins, or a national currency such as TZS), and its code works in `invoices.create()`, `subscriptions.create()` and `refunds.create()`. The code check before a request takes 3 to 10 capital letters and digits, the first a letter; it was exactly three letters. Which codes a store can use is still decided by the API.
- `Currency` gains `name` and `custom`: the name the store gave its own currency (None for a listed one) and whether the store added it. Both come last with None as the default, so an answer without them is read as before.
- README: the networks and tokens in the first paragraph are corrected, USDT is not offered on Base.
- The bundled OpenAPI snapshot is refreshed with the new fields.
- Dev dependencies unchanged, they are the current releases. The package itself still has no runtime dependencies.

## 2.1.0

- `CheckoutTrailStep` gains `reason`, `network` and `connection`: why a payment from the buyer's wallet failed (on `wallet_failed`), the network the buyer was paying on and how the wallet was connected (on `wallet_failed` and `tx_failed`). Each is a string, or None where it does not belong or was not reported. An answer without one of them is refused with `UnexpectedResponseError` naming the field, like every other field.
- `CheckoutStep.TX_FAILED`: the transaction the wallet sent failed on the network. In the trail and in `CheckoutFunnel.steps`.
- `WalletFailureReason` and `WalletConnection` hold the known values.
- Code that builds `CheckoutTrailStep(...)` by hand, for example in its own tests, passes the three values after `surface`.
- The bundled OpenAPI snapshot is refreshed with the new step and fields.
- Dev dependencies updated: mypy 2.5.0, ruff 0.17.8. The package itself still has no runtime dependencies.

## 2.0.0

Breaking:

- `Invoice` from the API is complete: `source` (`InvoiceSource`), `pricing` (`InvoicePricing | None`, None when priced in US dollars), `refunded_amount`, `fully_refunded` and `shortfall_usd_cents` are always set and have no defaults. An answer without one of them is refused with `UnexpectedResponseError` naming the field, like every other required field. Upgrade: drop the `is None` checks you used on these fields of invoices read with `invoices.create()`, `get()`, `list()`, `all()` and `cancel()`; code that builds `Invoice(...)` by hand passes the five values.
- `WebhookEvent.invoice` is an `EventInvoice`: the same invoice with these five fields `... | None`, because a webhook event is stored when it happens and can be redelivered from the dashboard at any time, and an event recorded before a field existed does not carry it. `Invoice` and `EventInvoice` share the base dataclass `InvoiceFields` (the common fields and `is_paid()`). Upgrade: code that reads `event.invoice` keeps its None checks for these fields; a parameter annotated `Invoice` that receives `event.invoice` takes `EventInvoice`, or `InvoiceFields` when it receives both.
- `WebhookVerifier`: the constructor takes `(secret, tolerance_seconds, clock)`, all required; `WebhookVerifier.create(secret, *, tolerance_seconds=300)` gives the verifier with the system clock. Upgrade: `WebhookVerifier(secret)` becomes `WebhookVerifier.create(secret)`, `WebhookVerifier(secret, tolerance_seconds=600)` becomes `WebhookVerifier.create(secret, tolerance_seconds=600)`; a test with its own clock calls the constructor.

Also in this release:

- `Invoice.shortfall_usd_cents`: how much less than the amount due a paid invoice was accepted with under the store's underpayment tolerance, in US cents rounded up; 0 when it was paid in full or is not paid. Read in webhook events too; None only in webhook events created before the underpayment tolerance (a stored event can be redelivered at any time).
- `InvoiceSummary.shortfall_usd_micros` and `shortfall_invoice_count`: the shortfall the paid invoices of the range were accepted with under the underpayment tolerance, in millionths of a dollar as a string, and how many of them.
- `Store.underpayment_tolerance` (`UnderpaymentTolerance`: `percent_bps`, `max_usd_cents`, `cap_percent_bps`, `cap_usd_cents`): how much less than the amount due new EVM invoices of the store accept, the smaller of the two applying. Read only; it is set in the dashboard with a wallet signature. Tron invoices always need the exact amount.
- The bundled OpenAPI snapshot is refreshed with the underpayment tolerance.
- Internal: one `Fields` helper reads every list of objects in an answer (the nested lists and the networks, currencies and unmatched transfers answers); error messages and the public API are unchanged.
- Dev dependency updated: ruff 0.17.7. Not taken: mypy 2.5.0 and ruff 0.17.8 (released less than 3 days ago). The package itself still has no runtime dependencies.

## 1.15.0

- Refunds: `refunds.create(invoice_id, amount=..., currency=..., network=..., token=..., refund_address=..., reason=..., idempotency_key=...)` asks for a full or partial refund (every argument optional; `amount` with `currency`) and returns a `CreatedRefund` with the refund and the buyer's `refund_url` (None when the wallet was passed); `refunds.list(invoice_id)` gives `InvoiceRefunds` with what is left to refund per network and token (`RefundableAmount`); `refunds.get(id)`, `refunds.cancel(id)` and `refunds.new_link(id)`. The input is checked before any request.
- `RefundStatus` and `RefundEventType` hold the known values; `RefundEventType.is_refund_event(type)`. `WebhookEvent` reads `refund.address_provided`, `refund.completed` and `refund.cancelled`: `refund`, with `invoice` None. Other events have `refund` None.
- `Invoice.refunded_amount` (`RefundedAmount` per network and token, in base units) and `Invoice.fully_refunded`, read when the API sends them.
- CSV exports: `exports.transactions(created_from=..., created_to=...)` and `exports.invoices(created_from=..., created_to=..., status=..., source=...)` return the file as a string without the byte order mark. `Transport` gains `get_text(path, query)`.
- `Limits.file_verified_max_invoice_usd_cents` and `Limits.dns_verified_max_invoice_usd_cents`: the per-invoice caps of a store with a verified website domain.
- `Stablevoy` takes `refunds` and `exports` as keyword arguments of its constructor; `Stablevoy.create()` and `Stablevoy.from_transport()` are unchanged.
- The bundled OpenAPI snapshot is refreshed with the refund and export routes.
- Dev dependencies unchanged: the pinned tools are current except ruff 0.17.7, not taken (released less than 3 days ago). The package itself still has no runtime dependencies.
- Needs the API with refunds and exports (December 2026).

## 1.14.0

- Subscriptions billed by invoice: `subscriptions.create(amount_usd_cents, interval=..., idempotency_key=...)` returns the subscription and, when it starts now, its first invoice with the `checkout_url`; `subscriptions.get(id)` gives a `SubscriptionDetail` with the last 24 periods and their invoices; `subscriptions.list()` and `subscriptions.all()` filter by status, external reference and created day; `subscriptions.cancel(id, at_period_end=...)` cancels at the end of the period or now, with no default. The price is `amount_usd_cents` or `amount` with `currency`, as for invoices.
- `SubscriptionStatus`, `SubscriptionInterval`, `SubscriptionCancelReason`, `SubscriptionPeriodStatus` and `SubscriptionEventType` hold the known values; `SubscriptionEventType.is_subscription_event(type)`.
- `WebhookEvent` reads the six `subscription.*` events: `subscription`, the period invoice in `invoice` with `checkout_url` (on `invoice_created` and `past_due`) and `failure` (on `invoice_failed`, and on a `past_due` whose invoice could not be made). `invoice.*` events read as before and have these fields None.
- `CheckoutLink().for_event(event, anchor)`: the anchored payment link of the period invoice of an event, with the same checks as `for_invoice()`.
- `InvoiceSource` of a period invoice: kind `InvoiceSource.SUBSCRIPTION`, with `subscription_id`, `period_index` and `period_attempt` (None for other kinds); `invoices.list(source="subscription")` lists them.
- `Currency.estimate_usd_cents(amount)`: an amount in another currency as US cents at the rate in `effective`, rounded up with integer math exactly as the API rounds it; None when the currency has no usable rate.
- `Stablevoy` takes `subscriptions` as a keyword argument of its constructor; `Stablevoy.create()` and `Stablevoy.from_transport()` are unchanged.
- The bundled OpenAPI snapshot is refreshed with the subscription routes, events and error codes.
- Dev dependency ruff 0.17.6.
- Needs the API with subscriptions (December 2026).

## 1.13.0

- Payout wallets in payment links: `PayoutAnchor` (the EVM and Tron wallets your shop confirmed) and `CheckoutLink().for_invoice(created, anchor)`, which returns an `AnchoredLink`: the payment link built from the site and the invoice id with `#payout=...`, and the networks whose wallet the anchor does not name. The Stablevoy payment page then refuses every other wallet, even one a compromised server would name. With no network left it raises `PayoutMismatchError`; a `checkout_url` on another site is refused.
- The `store.payout_changed` webhook event (the payout wallet a store uses changed) is documented on `WebhookEvent`.
- The bundled OpenAPI snapshot lists the new errors `return_url_off_site` and `return_url_without_website` (a return URL must be on the store website) and the key-public sign-in and payout errors.

## 1.12.0

- `Store.invoice_range` (`InvoiceRange`) with `contains(amount_usd_cents)`: the amounts an invoice of the store may have now, in US cents. It is the account bounds (the platform ones, or a higher or lower cap set for the account on request) narrowed by the store minimum and maximum; use it instead of computing a range from `platform.limits()`, which shows only the platform default.
- Needs the API with per-account invoice caps (November 2026); an older answer without the field is refused as an unexpected response.

## 1.11.0

- `stores.checkout_funnel(period=...)` or `stores.checkout_funnel(created_from=..., created_to=...)` (`CheckoutFunnel`): where buyers stop on the payment page, for the store's invoices created in a range of UTC days. How many opened the page (and where: `opened_on["page"]`, `opened_on["widget"]`), changed the network or token, copied the payment details, started a wallet, cancelled it or had it fail, sent the transaction, and how many saw a payment (`detected`) and were paid. The same range rules as `invoices.summary()`.
- `invoices.checkout_trail(invoice_id)` (`CheckoutTrail`, `CheckoutTrailStep`): the steps of one invoice, oldest first, each with the time it was first reached, from its creation to the outcome.
- `CheckoutStep` and `CheckoutSurface` hold the known step and surface names; responses keep them as strings, so a new step does not break this version.
- Needs the API with the payment page funnel (November 2026).

## 1.10.0

- Invoices priced in another currency: `invoices.create(amount=4999, currency="EUR")` with the amount in the smallest unit of the currency (4999 is 49.99 EUR), instead of `amount_usd_cents`. Give one form or the other, never both; `amount_usd_cents` is now optional for that, and a positional US cents amount works as before. The API converts the price once, at creation, rounded up to the cent, and keeps the rate.
- `Invoice.pricing` (`InvoicePricing`): the currency, amount, exponent, `usd_per_unit`, `rate_source` (`ecb` or `merchant`) and `rate_at` of an invoice priced in another currency; None for a USD invoice and on webhook events recorded before 19 November 2026.
- `currencies.list()`: every supported currency (`Currency`) with its exponent and the market rate in use (`MarketRate`). `currencies.for_store(store_id)`: the same with the store's own fixed rates (`StoreRate`) and the rate an invoice of the store would use now (`CurrencyRate`). A store's own rate is set in the dashboard only.
- New `ApiError.EXCHANGE_RATE_UNAVAILABLE` and `ApiError.CURRENCY_NOT_SUPPORTED`.
- `Stablevoy` takes `Currencies` as a fifth constructor argument; `Stablevoy.create()` and `Stablevoy.from_transport()` are unchanged.

## 1.9.0

- `Store.webhook_health` (`WebhookHealth`): the state of the store's webhook endpoint, None when the store has no webhook URL. `status` is `WebhookHealth.ACTIVE`, `WebhookHealth.FAILING` (at least 10 failed attempts, `pauses_at` says when it will be paused if it keeps failing) or `WebhookHealth.PAUSED` (failed for 24 hours; new events wait up to 30 days); also `failing_since`, `failed_attempts`, `paused_at` and `pause_reason`. The merchant resumes a paused endpoint in the dashboard. Needs the API with paused endpoints (November 2026); an older answer without the field is refused as an unexpected response.
- `UnmatchedTransfer.shared_with_stores` is documented as it is counted: the active stores that offer the network and pay out to the same wallet.
- Development: ruff 0.17.4.

## 1.8.0

- A store can pay out to its own address instead of the account one (set in the dashboard). `Store.payout_addresses` are now the addresses this store's new invoices use; `Store.payout_sources` (`PayoutSources`) says for each family whether it is the store's own (`PayoutSources.STORE`) or the account's (`PayoutSources.ACCOUNT`); `Store.account_payout_addresses` lists the account addresses. `evm_payout_status` and `evm_networks_blocked` follow the EVM address the store uses.
- `Store.archived_at`: when the store was archived, None while it is not.
- The webhook types `api_key.leaked` and `webhook_secret.leaked` are documented, and `store.payout_attention` carries `payout.source`.
- These need the API with store payout addresses (November 2026); an older answer without the new store fields is refused as an unexpected response.

## 1.7.0

- Stablevoy is moving to its own key formats: API keys `svk_live_...` / `svk_test_...` and webhook signing secrets `svwhsec_...`, each ending in a checksum. The SDK accepts them and the older `sk_live_` / `sk_test_` / `whsec_` in connect answers; older keys keep working.
- `check_api_key(value)` and `check_webhook_secret(value)` return a `KeyCheck`: `OK`, `MISTYPED` (a new-format key whose checksum does not match, so a character is wrong or missing) or `NOT_A_KEY`.

## 1.6.0

- `invoices.summary(period=...)` or `invoices.summary(created_from=..., created_to=...)`: totals of the invoices created in a range of UTC days (`InvoiceSummary`), with the count per status, the invoiced amount and the money received, also per network and token (`NetworkTotal`). Periods are in `SummaryPeriod`; one request covers at most 92 days, and a longer range is refused with `ApiError.INVALID_INVOICE_FILTER`.
- `unmatched_transfers.list()`: transfers to the payout wallet that matched no invoice, on the networks of the key's store (`UnmatchedTransfer`), each with `shared_with_stores`. Read only; they are attached to an invoice in the dashboard.
- `Limits` carries `api_keys_per_store` (`ApiKeysPerStore` with `plugin`, `mcp`, `api`), `open_invoices_per_store` and `invoices_per_minute_per_store`. New `ApiError.OPEN_INVOICE_LIMIT_REACHED`. These need the API of 7 November 2026; an older answer without them is refused as an unexpected response.
- `Stablevoy.__init__` takes `UnmatchedTransfers` as a fourth argument; `Stablevoy.create()` and `Stablevoy.from_transport()` are unchanged.

## 1.5.0

- `invoices.cancel(invoice_id)` cancels an invoice that is still waiting for its first payment: the payment page tells the buyer not to pay and the webhook `invoice.cancelled` is sent. Cancelling it again returns it unchanged. Once a payment has been seen the API refuses with `ApiError.INVOICE_NOT_CANCELLABLE`; money that still arrives after a cancel makes the invoice `paid_late`. New status `InvoiceStatus.CANCELLED` and webhook type `invoice.cancelled`.
- `invoices.create()` takes `expires_in_minutes`: how long the buyer has to pay this invoice, 15 to 10080 minutes (7 days). Outside the bounds the API answers `ApiError.INVALID_INVOICE_LIFETIME`.
- `Store.invoice_lifetime_minutes`: the store's payment window, None for the platform default. `Limits` carries `default_invoice_lifetime_minutes`, `min_invoice_lifetime_minutes` and `max_invoice_lifetime_minutes`.
- `Store.payout_addresses` (`PayoutAddresses` with `evm` and `tron`): the account's payout wallets per network family, None when not set. Read only; they are changed in the dashboard with a wallet signature.
- These fields need the API of 6 November 2026; an older answer without them is refused as an unexpected response.

## 1.4.0

- `Store` carries `evm_payout_status` (`plain`, `acknowledged`, `unacknowledged`, `unchecked`, or None without an EVM payout wallet, with `Store.EVM_PAYOUT_*` constants) and `evm_networks_blocked`: the enabled EVM networks new invoices leave out while the EVM payout wallet is not confirmed in the dashboard. `Store.evm_payout_needs_review()` tells it.
- `Store.can_accept_payments()` also counts the blocked EVM networks, so it is false for a store whose only networks are blocked.
- `ApiError.PAYOUT_ADDRESS_UNACKNOWLEDGED` names the error code an invoice gets when the EVM payout wallet is not confirmed and the store has no other network.
- New webhook type `store.payout_attention`: the EVM payout wallet of the account became unconfirmed, or is fine again. It carries no invoice; the data has `store` and `payout` (status, blocked networks, dashboard link).

## 1.3.0

- New webhook type `invoice.payment_flagged`: a payment of an invoice that is already paid, overpaid or paid late was flagged by sanctions screening. The invoice keeps its status; the flagged payment is in the event data under `payment`.
- `Store.connected_platform`: the plugin connected to the store in one click, or None. `Network` carries `forwarder_implementation`, `explorer_address_url` and `rpc_url`. `ApiError.limit_usd_cents` gives the limit an amount was refused for. All three were sent by the API and dropped.
- `invoices.list()` refuses a `limit` that is not a whole number (such as 5.5 or True) before sending, as Node does. Before, the API refused it.
- `invoices.create()` checks the idempotency key before sending: 1 to 255 printable ASCII characters without spaces, as the API requires. Before, a key with a line break or a non-ASCII letter failed inside http.client with an error outside `StablevoyError`.
- The search length is counted as the API counts it (UTF-16 units: an emoji is two), so a search the API would refuse is refused before it is sent.
- Webhook events now carry `source` on their invoice, as the API answers do. Events recorded before 3 November 2026 have none, and still verify.
- One-click connect: `StablevoyConnect.create().exchange(code=..., code_verifier=..., site=...)` redeems a connect code for the shop's API key and webhook secret (`ConnectedStore`). It needs no API key and is never retried, since the code works once.
- `stores.revoke_current_key()` revokes the key of the client, for a shop that disconnects. It is retried like a read.
- `Transport` has `delete()`. Your own implementation of `Transport` needs it too.
- Reads, and creates that carry an idempotency key, are also retried on the gateway errors 502, 504 and 520 to 524. nginx and Cloudflare answer with them for the few seconds the API restarts, so a call made then no longer fails at once. A 500 is still not retried.

## 1.2.0

- `Store` carries `networks_without_payout`: the enabled networks with no payout wallet for their family (EVM or Tron) on the account. Buyers are not offered them.
- `Store.can_accept_payments()` is false when no enabled network has a payout wallet, so every invoice would be refused. Check it before offering the payment method.
- `ApiError.PAYOUT_ADDRESS_NOT_SET` names the error code an invoice gets in that case.

## 1.1.0

- `invoices.list()` and `all()` take more filters: `source` (payment link, WooCommerce, Easy Digital Downloads, WHMCS, an API key made by hand, or not recorded; see `InvoiceSource`), `created_from` and `created_to` (UTC days as YYYY-MM-DD, both ends included) and `search` (an invoice id or the start of the external reference).
- Invoices carry `source` (`InvoiceSource`): how the invoice was made and, for a key, which one, on `list()`, `all()`, `get()` and `create()`.

## 1.0.1

- The timeout now bounds the whole request. Before, it only fired when the server went silent for that long, so a server sending its answer one byte at a time could keep a request open forever. A request out of time is cut off and retried where a repeat is safe, otherwise reported as a `TransportError`.
- An answer cut short or malformed at the HTTP level is a `TransportError` too; before, the standard library's `http.client` exception escaped as is.
- `timeout_seconds` must be more than 0 and at most 600; other values are refused with a `ConfigurationError` when the client is created.
- Security review of the change: certificate checks are unchanged (the default verified context), the watchdog timer is always cancelled, and no error message carries the key.

## 1.0.0

First release: invoices (create with an idempotency key, read, list and walk all pages), the store of the API key, limits, pricing and networks, typed errors with retries where a repeat is safe, and webhook signature verification. No dependencies, Python 3.11 or newer, fully typed.

Security: the base URL must be https (http only for localhost) and only a host, invoice ids must be UUIDs, redirects are never followed and every request has a timeout, so the API key cannot leak or reach another path.
