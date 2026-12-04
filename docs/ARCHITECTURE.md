# Architecture

```mermaid
flowchart LR
    WA[Whale Alert official WebSocket] --> C[Collector leadership lease]
    C --> N[Normalize and classify]
    N --> T[(PostgreSQL transaction)]
    T --> TX[Transactions and address movements]
    T --> O[Durable Telegram outbox]
    O --> D[Claim / retry / recover]
    D --> TG[Your Telegram chat]
    TX --> API[FastAPI authenticated API]
    TX -. commit notification .-> R[Redis event bus]
    R --> SSE[Authenticated SSE]
    API --> UI[Vue dashboard]
    SSE --> UI
    UI -. fallback polling .-> API
```

## Services

- `migrate`: Alembic schema upgrade and one-time default rule seeding.
- `api`: stateless API queries and management. No collection or external message delivery on API startup.
- `worker`: a supervised WebSocket collector and an independent durable outbox dispatcher.
- `db`: PostgreSQL for production. SQLite is intended for local development and isolated tests.
- `redis`: transient post-commit event notifications only. Outbox state never depends on Redis availability.
- `web`: Vue application served by unprivileged Nginx; authenticated API and event streams share one origin.

## Event processing

Whale Alert alerts include `blockchain`, `timestamp`, summary `amounts`, and a nested `transaction` with `hash` and `sub_transactions`. Sub-transactions are grouped by symbol and type. The API stores one normalized asset/type event per transaction identity, and aggregated address movements preserve input/output direction. Ownership comes from exact supported exchange aliases or user-maintained labels. A wallet labelled “Binance Hack 2026” is never automatically treated as Binance's exchange wallet.

Mixed owners within a side stay `Mixed / Unknown`. A known same exchange on both sides is `internal`; two different exchanges produce `exchange_transfer`. Unknown owners are not automatically attributed. UTXO change and mixed ownership require care, and ambiguous transactions do not create confident exchange flow signals.

Decimal values are represented as decimal strings in API responses and stored in PostgreSQL `NUMERIC`. The browser converts amounts to numbers for presentation and charts; use returned decimal strings for accounting or exports. Event identity deliberately coalesces same-asset/type sub-transactions within a blockchain transaction; individual token contract identities are not yet tracked separately.

## Transactional boundaries

The transaction, movements, and event-level notification intent commit together. Replaying the same identity produces no extra event or outbox item. Rules are combined with OR across rules and AND inside a rule; notification intents coalesce even when several rules and watches match. Rule evaluation is local and cannot expand upstream subscription coverage.

After commit, publishing an event ID to Redis refreshes the UI. Polling is the recovery path for missed events or a Redis outage, so no durable state is lost through the event bus.

Outbox claims use row locks (`SKIP LOCKED` on PostgreSQL), a compare-and-set update, expiring leases and a per-claim token. A stale sender cannot finalize a newer worker's claim. Telegram request timeout is shorter than the default claim lease. A response error is stored as a controlled code, never as a URL or an echoed vendor message.

## API

All `/api/*` business endpoints require `Authorization: Bearer <ADMIN_API_TOKEN>`. Query-string credentials are unsupported. OpenAPI is available at `/api/docs`; the schema itself contains no event data or credentials.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/system/status` | Collector/notifier heartbeats, configuration presence, data gaps and coverage. |
| `GET /api/transactions` | Paginated symbol/type/flow/USD/amount/score/time filters. |
| `GET /api/transactions/{id}` | Full normalized event and address evidence. |
| `GET /api/analytics/overview` | Windowed observed counts, estimates and global queue counts. |
| `GET /api/analytics/flows` | Observed exchange flow series and native asset totals. |
| `GET /api/analytics/stablecoins` | USDT/USDC chain/type aggregates. |
| `/api/rules` | List/create/replace/delete notification rules. |
| `/api/watchlist` | Watch address management, collected history and transaction-mediated graphs. |
| `/api/labels` | List/upsert/delete user-maintained owner labels. New events use the latest label. |
| `GET /api/notifications` | Paginated delivery records. |
| `POST /api/notifications/{id}/retry` | Requeue a dead letter only. |
| `GET /api/events` | Bearer-authenticated server-sent event stream. |

## Test boundaries

Domain/integration tests cover the official nested payload shape, deduplication, custom labels, ambiguous owners, scoring, watch scope, transactional outbox, failures and recovery. Tests run against SQLite and PostgreSQL in CI. Browser tests use a temporary database and real HTTP API with visibly marked synthetic events. The Compose job builds both images and verifies an empty unconfigured deployment, authentication and health.

Live paid provider access and real Telegram delivery require operator-supplied credentials. CI never sends messages or claims to verify a paid account connection.


## Browser-only sandbox

The public Pages site is a separate frontend build. `VITE_DEMO_MODE=true` selects a lazily imported in-memory adapter at build time; the normal deployment never ships its sample dataset. URL parameters cannot switch the deployment into sandbox mode. Demo transactions and scores are explicitly synthetic, have no real explorer links, and never reach the authenticated API, provider or Telegram.

The same screens run in both modes. English/Chinese messages are checked during builds. Preset rules are ordinary validated rule requests in production and temporary in-memory changes in the demo. Charts load on demand, with graph support in a separate chunk. Docker builds exclude environment files and local demo/test output.
