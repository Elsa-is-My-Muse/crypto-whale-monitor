# Data provenance, scoring and limitations

The program is open source under MIT. Third-party data, addresses, attribution databases, exchange names and provider services retain their own terms. A public source-code repository is not a public market-data redistribution service.

## Official sources

- [Whale Alert developer documentation](https://developer.whale-alert.io/): subscription schema, nested alert transaction schema, supported filters, ID-based resumption, current plans and personal-use restrictions.
- [Telegram Bot API](https://core.telegram.org/bots/api): `sendMessage`, response confirmation and `retry_after`.

Documentation reviewed on **December 4, 2026**. Plan terms, entitlements and supported networks may change. Current published Developer figures are USD 29.95/month, up to 100 alerts/hour, 14 chains and 100+ assets, with a trial. They are informational; the application does not assume the socket offers every transaction or implement billing. Enterprise and Enterprise Big are separate products.

## Coverage

The initial source adapter subscribes to selected symbols and Transfer/Mint/Burn above `WHALE_ALERT_MIN_USD`. Official minimum USD threshold is currently 100,000. It sends only documented subscription fields. `WHALE_ALERT_HOURLY_LIMIT` records expected entitlement in the UI; it is not sent as an undocumented server-side limit.

Local rules evaluate events **after** reception. A 100 BTC or 1,000 ETH rule cannot recover an event below the configured upstream USD threshold. Likewise, a watched wallet's smaller transactions may be absent. Collected counts, observed balance deltas, historical activity and exchange flows describe this partial feed only.

- Addresses appear only when input/output details are supplied.
- A reported balance is the provider's snapshot at a transaction timestamp, never an implied live balance.
- First observation does not establish previous inactivity. Dormancy requires an earlier collected observation.
- Reconnection beyond the five-minute provider resumption window is visibly recorded. Account filtering, upstream outages or rate-limit omissions cannot all be detected from the stream alone.
- Blockchain reorg rollback and independent finality verification are not implemented; the app records provider-reported events.
- Symbol/type-level grouping can merge same-symbol assets in a transaction; token contract-address disambiguation is not implemented.
- Flow aliases initially cover five exchanges only. Missing labels stay unknown; user labels are operator assertions and can be incorrect.
- Arbitrary address history, complete exchange accounting, cost basis and chain-wide balances require additional licensed/provider or direct-chain adapters.

## Stablecoin events

A mint or burn is a recorded on-chain event. Treasury inventory changes are not automatically changes in circulating market supply. Two equal amounts on different chains do not establish a bridge; validated bridge message/nonce links and chain-specific finality are future work.

## Attention score v1

| Component | Points | Evidence |
| --- | --- | --- |
| Amount magnitude | 0–35 | Clipped log-scale USD estimate. |
| Exchange direction | 0–20 | 20 for inflow/exchange transfer; 10 for outflow; 0 for internal/unknown. |
| Stablecoin supply event | 0–15 | Observed USDT/USDC mint or burn. |
| Observed dormancy | 0–15 | Watched address inactivity relative to an earlier collected event and its configured threshold. |
| Amount percentile | 0–15 | Empirical percentile among up to 1,000 earlier same-symbol observations, only after 20 samples. |

Scores sum to 0–100. The ≥60 “high attention” threshold is a product prioritization choice. The API exposes all components, sample count, model version, percentile availability and `calibrated=false`. The model is not backtested or calibrated, does not produce financial-risk probabilities, and cannot confirm intent or price direction. USD prices are provider estimates, not execution quotes.

## Delivery semantics

Database uniqueness prevents replay and overlapping rules from creating duplicate intents. Telegram itself has no idempotency key. A timeout or process crash after acceptance can still produce repeated messages. The system therefore offers durable, retryable delivery intent, not mathematically exact-once end-to-end delivery. Keep the event ID when correlating notifications.

The initial dispatcher sends sequentially at just under one message per second per worker. Deploy one worker until a global rate limiter is added. Provider or Telegram downtime can delay or prevent events/notifications; inspect heartbeat, gap and dead-letter indicators.

## Screenshots and tests

`scripts/browser_server.py` creates an isolated temporary database with synthetic events. The dashboard marks `synthetic_fixture` rows with a visible banner. Browser tests and documentation screenshots never present these as live market data. Normal startup does not seed transactions or send test messages.
