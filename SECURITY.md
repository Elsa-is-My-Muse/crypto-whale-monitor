# Security policy

## Supported release

The `main` branch and latest 0.1.x release receive fixes during this initial development stage. This is single-owner self-hosted software, not a multi-tenant authorization service.

## Reporting

Do not publish exploitable details, `.env` files, real provider/bot tokens, watchlists or unredacted request URLs in issues. Use GitHub's **Security → Report a vulnerability** on this repository when available. If unavailable, open a minimal issue asking for a private contact channel without including vulnerability details or credentials.

## Deployment assumptions

- Keep the gateway on loopback or a trusted network; terminate TLS before remote use.
- Choose a random admin token (at least 24 characters). It authorizes both data reads and administrative actions.
- Browser login uses only current-tab session storage. A browser compromise or extension can still access the token; this is not hardware-backed credential storage.
- Do not expose PostgreSQL/Redis publicly. Maintain encrypted/offline backups and rotate leaked credentials at the original provider.
- Logs use controlled Telegram error codes because Telegram API URLs contain bot credentials.
- Provider payloads are stored for evidence after key-name-based secret redaction. This is not a general-purpose PII scrubber.
- User-defined labels and observed addresses can be sensitive. Protect database backups accordingly.

MIT applies to this software, not third-party data or services. The app cannot sign transactions, execute trades or store wallet keys.
