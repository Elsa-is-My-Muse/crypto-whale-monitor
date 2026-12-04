# GitHub research and adoption decisions

Research date: **2026-12-04**. Repository metadata and READMEs were read directly from the GitHub REST API. Star counts are a dated snapshot, not a quality score or evidence that any individual feature caused adoption. Only product and documentation patterns were studied; no third-party implementation was copied.

Searches included `whale-alert in:name stars:>5`, `crypto whale monitor in:name,description stars:>5`, and a broader `whale alert telegram` search. Broad README searches also return large resource lists, so those results were excluded as direct product comparisons.

| Repository | Stars at review | What was actually useful | Decision here |
| --- | ---: | --- | --- |
| [louislam/uptime-kuma](https://github.com/louislam/uptime-kuma) | 95,197 | Public demo, screenshots, Docker instructions, multiple languages and clear contribution entry points | Ship an interactive sandbox, English/Chinese UI and a short tour before asking visitors to deploy |
| [freqtrade/freqtrade](https://github.com/freqtrade/freqtrade) | 57,547 | Clear scope, documentation, example-driven setup, testing guidance and contribution routes | Keep capabilities and limitations explicit; add usable alert recipes and contributor tasks |
| [caronc/apprise](https://github.com/caronc/apprise) | 17,938 | A focused notification interface with concrete setup examples and documented services | Document notification semantics and actionable examples; keep additional channels a scoped future integration |
| [Driftgrocontact/spout-osint-whale-alerts](https://github.com/Driftgrocontact/spout-osint-whale-alerts) | 53 | Visual examples and an explicit explanation of the sample-data demo | Label every sandbox screen and preserve clear evidence paths |
| [tigusigalpa/whale-alert-go](https://github.com/tigusigalpa/whale-alert-go) | 22 | Typed provider contracts, string monetary precision, retries and key-redaction guidance | Preserve the existing decimal/backend contracts and delivery regressions as adoption features grow |
| [NYXBAM/CryptoWhaleMonitor](https://github.com/NYXBAM/CryptoWhaleMonitor) | 7 | Concise problem statement, supported chains and Telegram setup | Keep the first screen and README focused on collection, evidence and reliable alerts |

The project baseline was 1 star and 0 forks at this review. These are **not promised growth targets**.

## Implemented in v0.2

- Browser-only public demo with useful interactions and no credential requirement.
- Explicit synthetic provenance, temporary edits, reload reset and no outbound messaging.
- English and Chinese interfaces with immediate switching and persisted language preference.
- Automatic translation coverage and placeholder validation.
- Deferred chart loading; address graph support is loaded separately.
- GitHub Pages deployment after a browser check of the production static artifact.
- Clear demo/deploy/contribute README paths, one-click rule presets, alert recipes and scoped contributor tasks.
- Feature request form, contribution guidance and release notes.

## Next evidence to collect

1. Can an unfamiliar visitor explain the product and complete the demo tour without help?
2. Can an operator deploy successfully from the documented instructions? Collect redacted failure reports.
3. With an operator-owned provider account, measure source reconnects, alert latency and notification recovery. Publish the actual test conditions.
4. Which requested provider or notification adapter has a maintainer and a reliable, licensed test fixture?
5. Track useful bug reports, recurring users, merged external contributions and resolved onboarding issues alongside stars.

## Release communication

Describe the real use case, show the demo, explain self-hosting and disclose the paid live-data dependency. Share only in relevant communities under their posting rules. Do not buy stars, use engagement bots, mass-open promotional issues, or claim trading performance that was not measured. Prepared bilingual release text is in [LAUNCH.md](LAUNCH.md); no external promotional messages are sent by this repository.
