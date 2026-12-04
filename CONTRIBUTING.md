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
