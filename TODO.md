# To do

## Before 22 Dec 2026: cost guards for when the upgrade credit ends

The billing account is already paid (upgraded on 10 Nov 2026). Its upgrade credit runs to 22 Dec 2026; after that, usage beyond the free tier is billed to the card, so these guards keep the monthly cost bounded.

- [x] Budget: set `monthly_budget_usd` to 10 in Terraform (a console edit is reverted by the next bootstrap apply), with alerts at 50%, 90% and 100% of spend and 100% of forecast. Done 3 Dec 2026.
- [x] Hard cap: add a **Spend cap enforcement** budget for Cloud Run at $5 a month. Done 3 Dec 2026, with the Budget API, since Terraform's provider can't manage spend caps yet ([deploy runbook](docs/runbooks/deploy.md#the-cloud-run-spend-cap)).
- [x] Cerebras: decide whether to set `bandit_daily_usd = 0` and disable `canary.yml` (the bandit comparison ended 23 Nov), and lower `paid_daily_usd` to 0.15. Decided 3 Dec 2026: no change for now. The bandit ($0.25 a day at most) and the daily canary stay on, and the paid fallback's cap stays at $0.50 a day; to be looked at again when the prepaid Cerebras credit needs a top-up. Looked at again 21 Dec 2026, before a top-up: the bandit is off (`bandit_daily_usd = 0`), the canary asks once a week, on Mondays, as the live demo's check, and the paid fallback's cap stays at $0.50 a day ([ADR-0039](docs/decisions/0039-maintenance-mode.md)).
- [x] Live demo: decide whether the web UI and MCP server stay up after 22 Dec at the cost estimated below, or come down. Decided 3 Dec 2026: they stay up. Record the footage below first. If they come down, take out the links to them: the README's "Try it" line, the project page (its status line and the deployment section), `scripts/check_links.py` and the case study's live-demo link.
- [x] Footage: while the demo still runs on the credit, record a fresh 1-minute demo video and the run trace of one live question (`uv run poe demo-up`, the scripted recorder, then `uv run poe demo-down`) for the case study at https://vinayakmokashi.github.io/work/filings-research-copilot/. Keep the raw footage outside the repo; commit only the trimmed video and the trace JSON next to the 25 Nov recording in `docs/site/media/`, then update the case study to use them. Recorded 3 Dec 2026: `docs/site/media/demo-2026-12-03.mp4` and `demo-2026-12-03-trace.json` (#153). Its answer has an error, kept as recorded: it gives the $94 million rise in the R&D of Boeing's unallocated items (2022 10-K, PDF page 26) as the company's, whose R&D rose $603 million (PDF page 28) ([validator guide](docs/concepts/validator-loop.md#pitfalls-we-hit)).
- [x] Data bucket: its 90-day delete rule would have removed the deploy bundle uploaded on 2 Nov around 31 Jan 2027. Done 29 Nov 2026: the rule is removed. The backups bucket's 180-day rule, which would have removed the only Qdrant snapshot and facts dump around 1 May 2027, is removed with it.

Estimated cost after the trial (28 Nov 2026 estimate, not a measurement): about $2.35 to $4.20 a month on Google Cloud, plus about $5 to $8.50 a month on Cerebras. Measured from the billing export, 12 Nov to 1 Dec 2026, scaled to a month: about $2.65 on Google Cloud after Cloud Run's free tier (the stopped database's storage $2.05, Secret Manager $0.38, the registry $0.20), and about $4.40 to $5.60 on Cerebras.

## Since 21 Dec 2026: maintenance mode

- [x] The weekly evaluation: its schedule ended after the run of 20 December, and it runs by hand only, within the same caps ([ADR-0039](docs/decisions/0039-maintenance-mode.md)).
- [x] Dependabot: no routine version updates (`open-pull-requests-limit: 0`); security updates for the repository's alerts still come.

Expected cost from here: about $2.65 a month on Google Cloud (measured above), and a few cents a month on Cerebras, from the prepaid credit, for the weekly canary's paid fallback. Watch for a `canary-failure` issue (the live demo broke), a security pull request and the budget's alerts.
