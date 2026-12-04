# Roadmap

The release starts with dependable collection and notifications. Checkboxes distinguish shipped foundations from research and planned connectors.

- [x] Official Whale Alert alert adapter, validation, reconnection and gap reporting.
- [x] PostgreSQL events, address movements, versioned migrations and exact decimal response strings.
- [x] Configurable rules, deduplicated transactional notification intent and Telegram retry recovery.
- [x] Separate Vue dashboard, authenticated APIs, observed exchange/stablecoin analytics.
- [x] Watchlists, provider balance snapshots, collected histories and transaction-mediated graphs.
- [x] Local and PostgreSQL tests, browser tests and Docker Compose validation.
- [ ] Live-account acceptance report with operator-owned Whale Alert and Telegram credentials.
- [ ] Contract-address asset identity and reorg/finality reconciliation.
- [ ] Licensed historical backfill and explicit gap completion tracking.
- [ ] Direct EVM/TRON/XRP adapters for watched-address balances and activity.
- [ ] Additional attributed exchange labels with source evidence and confidence.
- [ ] Validated bridge-message adapters for cross-chain transfer attribution.
- [ ] Historical feature store, time-split backtesting, model calibration and drift monitoring.
- [ ] Shared Telegram/global source rate limiting for multiple worker replicas.
- [ ] Retention/archival tools, metrics exporters and larger-volume query benchmarks.
- [ ] Multi-user identity, permissions and optional English dashboard locale.

Model-based intelligence depends on sufficiently representative historical data. It will not be described as a calibrated financial-risk model without published validation.
