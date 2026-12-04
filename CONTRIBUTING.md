# Contributing

Issues and pull requests are welcome. Discuss new provider integrations and schema changes before implementing large additions.

1. Install the pinned Python dependencies and frontend `npm ci` dependencies.
2. Use your own development `.env`; never commit credentials or private watchlists.
3. Add meaningful regression coverage for changes to normalization, attribution, identity, rule evaluation or delivery recovery.
4. Run `python -m pytest backend/tests -q`, `python -m ruff check backend scripts`, and `python -m ruff format --check backend scripts`.
5. Run `npm run format:check`, `npm run build` and `npm run test:e2e` in `frontend`. Browser fixtures must remain visibly synthetic and must never call real messaging services.
6. Include a versioned Alembic migration for schema changes. Update bilingual README material and limitations when behavior changes.

Use conventional, descriptive commits, such as `fix: preserve unknown ownership for mixed outputs`. Explain the trigger, changed behavior, validation and limitations in pull requests. Avoid claims of complete chain coverage or calibrated risk without supporting evidence.

By contributing you agree that your original contribution is distributed under the project's MIT license. Follow respectful, technical discussion; do not submit private keys, stolen datasets or third-party content you cannot share.


## Pick a first contribution

Inspect the UI without provider credentials using [the sandbox guide](docs/DEMO.md). For a full development stack, use the README. Review [community conduct](CODE_OF_CONDUCT.md) before participating.

| Area | A bounded first task | Acceptance evidence |
| --- | --- | --- |
| Localization | Improve one awkward English phrase and its Chinese context | Both locales remain readable; locale check and build pass |
| Operator docs | Reproduce setup on your OS and fix a concrete missing step | Exact environment and redacted command/result |
| Alert recipes | Propose a rule with a clear observation use case | Exact filter JSON, coverage limits and a matching example |
| Accessibility | Improve keyboard access to an existing interaction | Reproducible keyboard behavior and a focused browser check |

These are suggested scopes, not pre-assigned issues. Before a larger adapter or schema change, open a feature request or [discussion](https://github.com/Elsa-is-My-Muse/crypto-whale-monitor/discussions) describing the official provider contract, licensing, failure behavior and a shareable test fixture.

For UI changes, run both the authenticated suite and the built sandbox:

```bash
cd frontend
npm run format:check
npm run build
npm run test:e2e
npm run build:demo
npm run test:demo
```

When testing a hosted subpath, use the same `VITE_BASE_PATH` for `build:demo` and `test:demo`. Keep demo and production output separate. Never add live provider data, private watchlists or a Telegram destination to the public sandbox.
