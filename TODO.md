# To do

## Before 22 Dec 2026: cost guards for when the upgrade credit ends

The billing account is already paid (upgraded on 10 Nov 2026). Its upgrade credit runs to 22 Dec 2026; after that, usage beyond the free tier is billed to the card, so these guards keep the monthly cost bounded.

- [ ] Budget: set `monthly_budget_usd` to 10 in Terraform (a console edit is reverted by the next bootstrap apply), with alerts at 50%, 90% and 100% of spend and 100% of forecast.
- [ ] Hard cap: add a **Spend cap enforcement** budget for Cloud Run at $5 a month.
- [ ] Cerebras: decide whether to set `bandit_daily_usd = 0` and disable `canary.yml` (the bandit comparison ended 23 Nov), and lower `paid_daily_usd` to 0.15.
- [ ] Live demo: decide whether the web UI and MCP server stay up after 22 Dec at the cost estimated below, or come down. Record the footage below first. If they come down, take out the links to them: the README's "Try it" line, the project page (its status line and the deployment section), `scripts/check_links.py` and the case study's live-demo link.
- [ ] Footage: while the demo still runs on the credit, record a fresh 1-minute demo video and the run trace of one live question (`uv run poe demo-up`, the scripted recorder, then `uv run poe demo-down`) for the case study at https://vinayakmokashi.github.io/work/filings-research-copilot/. Keep the raw footage outside the repo; commit only the trimmed video and the trace JSON next to the 25 Nov recording in `docs/site/media/`, then update the case study to use them.
- [x] Data bucket: its 90-day delete rule would have removed the deploy bundle uploaded on 2 Nov around 31 Jan 2027. Done 29 Nov 2026: the rule is removed. The backups bucket's 180-day rule, which would have removed the only Qdrant snapshot and facts dump around 1 May 2027, is removed with it.

Estimated cost after the trial (28 Nov 2026 estimate, not a measurement): about $2.35 to $4.20 a month on Google Cloud, plus about $5 to $8.50 a month on Cerebras.
