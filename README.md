<p align="center"><img src="frontend/public/whale.svg" width="76" alt="Crypto Whale Monitor"></p>
<h1 align="center">Crypto Whale Monitor</h1>
<p align="center"><strong>Follow the flow. Keep the evidence.</strong><br>Self-hosted on-chain transaction intelligence with durable Telegram alerts.</p>
<p align="center"><a href="https://github.com/Elsa-is-My-Muse/crypto-whale-monitor/actions/workflows/ci.yml"><img src="https://github.com/Elsa-is-My-Muse/crypto-whale-monitor/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-73cfa9" alt="MIT license"></a> <img src="https://img.shields.io/badge/Python-3.12+-88a9dc" alt="Python 3.12+"> <img src="https://img.shields.io/badge/Vue-3-73cfa9" alt="Vue 3"></p>
<p align="center"><a href="https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/"><strong>Try the interactive demo →</strong></a> · <a href="docs/ALERT_RECIPES.md">Alert recipes</a> · <a href="CONTRIBUTING.md">Contribute</a></p>
<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="docs/DEPLOYMENT.md">Deployment</a> · <a href="docs/ARCHITECTURE.md">Architecture</a> · <a href="docs/DATA_AND_LIMITATIONS.md">Data & limitations</a></p>

[![English dashboard with explicitly labelled synthetic sandbox data](docs/assets/demo-en.png)](https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/)

*The public sandbox uses clearly labelled synthetic examples. Real deployment starts empty; live collection requires your own Whale Alert credentials. English and Chinese UI included.*

## What it does

A Docker Compose application that connects to the **official Whale Alert WebSocket**, validates and deduplicates events, stores them in PostgreSQL, evaluates rules, and reliably queues Telegram notifications. A separate Vue dashboard exposes the evidence and delivery state.

| Module | Available in v0.2 |
| --- | --- |
| Live transactions | BTC, ETH, USDT, USDC, XRP and TRX by default; amounts, USD estimates, ownership, inputs/outputs, timestamps and explorer links; paginated filters and CSV export. |
| Exchange flows | Binance, Coinbase, OKX, Kraken and Bitfinex; inflow, outflow, exchange-to-exchange transfers; same-exchange movements excluded. Mixed ownership stays ambiguous. |
| Address tracking | Watchlist, collected transaction history, observed address deltas, timestamped provider balance snapshots, dormancy relative to collected history, and address → transaction → address graphs. |
| Stablecoins | USDT/USDC mint, burn and transfers grouped by chain. Exchange inflows remain queryable. No unsupported bridge or circulating-supply claims. |
| Attention ranking | Transparent, versioned heuristic with component scores and historical sample counts. **Uncalibrated; not a market-risk probability.** |
| Telegram | Transactional outbox, event-level deduplication, leased claims, exponential retry, `retry_after`, dead letters and manual recovery. |

This release adds a public sandbox, bilingual UI and one-click alert presets to the collection and notification foundation. Calibrated anomaly detection, historical backfill, direct RPC balance adapters and bridge attribution are **roadmap items**, not current features.

## Try it first

**[Open the demo — no key, account or deployment needed](https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/).** Inspect transactions, compare flows, view address history, create rules and retry a sample delivery. All data is synthetic; edits reset on reload and no messages are sent. [Take the two-minute tour](docs/DEMO.md).

To try it locally with only Node.js 22.12+:

```bash
cd frontend
npm ci
npm run dev:demo
```

Use **Alert rules → Start with a useful rule** for exchange inflows ≥ $10M, stablecoin minting ≥ $50M, or BTC exchange outflows ≥ 100. The same presets work in your own deployment through the validated API. [Understand the conditions and source coverage](docs/ALERT_RECIPES.md).

## Run with Docker

Requires Docker Engine/Desktop with Docker Compose v2, Python 3 for the optional configuration helper, and your own API credentials for live collection.

```bash
git clone https://github.com/Elsa-is-My-Muse/crypto-whale-monitor.git
cd crypto-whale-monitor
python scripts/init_env.py
# Edit .env: add WHALE_ALERT_API_KEY and optional Telegram credentials.
docker compose up -d --build
```

Open **http://localhost:8080**, then sign in using `ADMIN_API_TOKEN` from your local `.env`. The helper creates random access/database secrets without printing them. You can use `cp .env.example .env` and fill all secrets manually instead.

Without a Whale Alert API key, the stack still starts, the dashboard shows a configuration state, and no market events are generated. Telegram defaults to disabled. To enable future matching alerts, set:

```dotenv
TELEGRAM_ENABLED=true
TELEGRAM_BOT_TOKEN=your-own-bot-token
TELEGRAM_CHAT_ID=your-own-chat-id
```

After changing credentials:

```bash
docker compose up -d --force-recreate api worker
docker compose logs --tail=100 worker
```

The only host-published service is the web gateway, bound to `127.0.0.1` by default. PostgreSQL, Redis and the API stay on the Compose network. Use a TLS reverse proxy or an SSH tunnel for remote access. See [deployment, backups and recovery](docs/DEPLOYMENT.md).

## Data contract and reliability

- **Official integration:** `wss://leviathan.whale-alert.io/ws`; nested `transaction.sub_transactions`, full input/output records and decimal strings. No scraping of the public website or social media.
- **Idempotent storage:** a stable chain/hash/asset/type identity prevents duplicate replay inserts. Transaction rows and Telegram outbox entries commit together.
- **One active collector:** database leadership leases avoid multiple workers consuming the same account subscription. Leadership failure closes the socket.
- **Bounded replay:** a stable subscription ID resumes eligible missed alerts for the provider's documented window, up to five minutes. Longer outages are recorded as visible data gaps. There is no silent claim of full backfill.
- **Persistent notifications:** PostgreSQL owns delivery state. Redis is only the dashboard event bus; if it is unavailable, the UI falls back to 15-second polling.
- **Honest delivery:** Telegram acknowledgement marks `sent`. A crash after Telegram accepts but before the database commit can cause a duplicate on retry; the message includes its event ID.

The Developer plan is subscription-filtered and rate-limited. **It does not provide a complete blockchain ledger or arbitrary address activity**, and a local rule cannot recover events excluded upstream. The current official Developer offer is personal-use-only; the MIT software license does not grant data redistribution rights. Confirm plan terms with [Whale Alert](https://developer.whale-alert.io/) before commercial/public data use. See [data provenance, scoring and coverage](docs/DATA_AND_LIMITATIONS.md).

## Local development

Backend, using SQLite for local work only:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.lock
python -m pip install --no-deps -e backend
# Set ADMIN_API_TOKEN in your environment or local .env (24+ random characters).
python -m app.cli init-db
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

The Vite server proxies `/api` to port 8000. Start `python -m app.worker` separately when using a real API key. PostgreSQL is the supported multi-worker deployment database.

## Verify

```bash
python -m pytest backend/tests -q
python -m ruff check backend scripts
python -m ruff format --check backend scripts
cd frontend
npm ci
npm run build
npx playwright install chromium
npm run test:e2e
npm run build:demo
npm run test:demo
```

Browser tests launch an isolated temporary database, a real FastAPI server and the real Vue application. All fixture data is synthetic and visibly marked. No API key, Telegram bot or external message delivery is used. On Windows, set `CWM_PYTHON` to the virtual environment interpreter if it is not activated. Set `CWM_BROWSER_CHANNEL=chrome` to use an already installed Chrome.

GitHub Actions validates SQLite and PostgreSQL, migrations, the production UI, browser interactions, and the Docker Compose stack. The separate [demo workflow](.github/workflows/pages.yml) tests the built static site under its hosted subpath before publishing it. See the [CI workflow](.github/workflows/ci.yml).

## Project layout

```text
backend/app/          FastAPI, normalization, rules, collector and outbox
backend/migrations/   Versioned Alembic schema migrations
backend/tests/        Domain and integration regression tests
frontend/src/         Vue 3 + TypeScript + ECharts dashboard
frontend/e2e/         Playwright tests against the actual API
scripts/              Configuration helper and isolated test server
deploy/               Unprivileged Nginx gateway configuration
docs/                 Operations, data limitations and UI screenshots
compose.yaml          PostgreSQL + Redis + migrate + API + worker + web
```

## Contributing and security

Start with [small contribution scopes](CONTRIBUTING.md#pick-a-first-contribution) and [ROADMAP.md](docs/ROADMAP.md). Ask usage questions in [Discussions](https://github.com/Elsa-is-My-Muse/crypto-whale-monitor/discussions), or use the bug/feature templates in Issues. [GitHub research and adoption decisions](docs/GITHUB_RESEARCH.md) explain what informed this release. Please report security issues using [SECURITY.md](SECURITY.md). Do not attach `.env`, provider keys, bot tokens, private watchlists, or unredacted deployment logs to issues.

Licensed under [MIT](LICENSE). This software is independent of Whale Alert, exchanges, token issuers and Telegram. It does not execute trades, sign transactions or custody funds.
