# Deployment and operations

## Configuration

Run `python scripts/init_env.py` once in the repository root. It creates `.env` with randomly generated database and admin secrets, preserves existing files, and does not print credentials.

| Variable | Purpose / default |
| --- | --- |
| `ADMIN_API_TOKEN` | Required random access secret, at least 24 characters. Keep it private. |
| `POSTGRES_PASSWORD` | Required database password; generated hex is safe in the database URL. If choosing your own, use URL-safe characters. |
| `WHALE_ALERT_API_KEY` | Your official provider key. Blank leaves the collector waiting for configuration. |
| `WHALE_ALERT_SYMBOLS` | `btc,eth,usdt,usdc,xrp,trx` |
| `WHALE_ALERT_MIN_USD` | `1000000`; upstream floor is USD 100,000. Local rules cannot bypass it. |
| `WHALE_ALERT_HOURLY_LIMIT` | `100`; descriptive expected account entitlement, **not a subscription parameter or a guarantee**. The provider enforces the plan. |
| `TELEGRAM_ENABLED` | `false`; only future matching events create notifications when enabled. |
| `TELEGRAM_BOT_TOKEN` | Your own Telegram bot token; retained on the server only. |
| `TELEGRAM_CHAT_ID` | Destination you control; start a conversation with the bot or add it to your own group first. |
| `BIND_ADDRESS` | `127.0.0.1` |
| `WEB_PORT` | `8080` |

Whale Alert developer credentials are separate from its dashboard account. Obtain your key from the [official developer console](https://developer.whale-alert.io/). Check the current plan and licensing before using the feed beyond personal use. The code does not automatically purchase subscriptions.

Use [Telegram's official Bot API documentation](https://core.telegram.org/bots/api) for bot setup and `getUpdates`. Never paste a URL containing your bot token into a public issue, screenshot, shared shell history or log. The app does not send setup messages automatically.

## Start and verify

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 worker
```

Open `http://localhost:8080`. The startup migration service must complete before the API and worker start. The gateway is unprivileged Nginx on container port 8080. `/api` is proxied to FastAPI, keeping a single origin for authentication and event streaming.

Liveness is `/health/live` on the internal API; readiness checks the database schema at `/health/ready`. The public gateway health endpoint is `/health`. Authenticated status is `/api/system/status`. The dashboard accurately shows `waiting_configuration`, `connecting`, `subscribing`, `connected`, `reconnecting`, and missing/stale heartbeats.

The source subscription uses one stable ID. A database leadership lease prevents ordinary duplicate collectors, while event and outbox uniqueness protect replay. Keep **one worker replica** for the initial release; PostgreSQL supports independent notification claims, but a global distributed Telegram rate limiter is not implemented.

## Remote access

The default is local-only. Prefer SSH forwarding:

```bash
ssh -L 8080:127.0.0.1:8080 your-server
```

For a public hostname, terminate TLS with your reverse proxy, forward to the loopback gateway, and preserve `Authorization`. Disable proxy buffering for `/api/events`; allow at least a 90-second read timeout. Change `BIND_ADDRESS` only when a trusted network or proxy requires it. Do not publish PostgreSQL or Redis ports. The single-owner bearer token is not a multi-user permission system.

## Database backup

PostgreSQL is the system of record; Redis is disposable. Retain database backups and `.env` separately with appropriate access controls.

On Linux/macOS, capture a custom-format backup:

```bash
docker compose exec -T db pg_dump -U monitor -d monitor -Fc > monitor-backup.dump
```

On Windows PowerShell 5, redirecting native binary output may corrupt it. Use this cross-platform Python command instead:

```bash
python -c "import pathlib,subprocess; data=subprocess.check_output(['docker','compose','exec','-T','db','pg_dump','-U','monitor','-d','monitor','-Fc']); pathlib.Path('monitor-backup.dump').write_bytes(data)"
```

Backups can be large; for larger installations stream to a binary file handle with `subprocess.run(..., stdout=file)`. Store backups outside the checkout. Test restoration on an isolated database before relying on a backup. Restoration into an existing deployment replaces its contents; schedule it explicitly rather than running destructive commands blindly.

## Upgrade

```bash
git pull --ff-only
docker compose build
docker compose stop worker api
docker compose run --rm migrate
docker compose up -d --build --force-recreate
```

The image build runs before stopping services and before migrations. Take a backup first. Schema changes are versioned under `backend/migrations`; review downgrade support before rolling back. The initial schema has an explicit reverse migration.

## Notification recovery

1. Look at the persisted failure code and attempt count in **通知投递**.
2. Correct bot/chat configuration or permissions.
3. Recreate API and worker after changing `.env`.
4. Use **重新投递** for dead letters. Pending and in-flight messages cannot be manually reset through the API.

HTTP 429 respects Telegram's `retry_after`; network and server failures use bounded exponential retry. Permanent 4xx responses enter dead letters. Lost workers' notification leases expire and can be reclaimed. An event ID helps identify the unavoidable acknowledgement-crash duplicate window.

## Data gaps and disk use

The provider resumes eligible alerts for up to five minutes with the same subscription ID. Older outages create visible gap records; the app has no Enterprise historical backfill adapter. Address history is collected-alert history, not arbitrary wallet history. Provider coverage and rate limits can create omissions that cannot be measured from the socket alone.

There is no automatic data retention/purge in v0.1. Monitor PostgreSQL disk growth and backup volume; size storage according to traffic and retention needs. Container JSON logs rotate at 10 MB × 3 files for long-running services. Plan archival and deletion policies before high-volume deployment.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Configuration waiting | Set an official developer API key, then recreate worker. |
| Reconnect loop | Provider key validity, account plan, network egress and subscription filters. No credentials are returned in status or exception messages. |
| No small transfers | Upstream USD floor and account subscription coverage. Local thresholds do not fetch excluded data. |
| No Telegram queue entries | `TELEGRAM_ENABLED`, matching enabled rules or watch addresses, and future events after activation. |
| Queue errors | Bot ownership, started chat/group permissions, 429 wait, dead-letter code. |
| UI stream degraded | Redis connectivity. The UI retains polling; transaction storage and notification recovery use PostgreSQL. |
| Readiness failure | Database credentials, migration logs and schema version. |
| Address balance unknown | The provider did not supply a balance snapshot; use an additional chain adapter for live balances. |
