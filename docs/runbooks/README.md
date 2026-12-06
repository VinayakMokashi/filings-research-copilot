# Runbooks

Step-by-step operating procedures, written when something becomes operable.

| Runbook | Status |
|---|---|
| [Local setup](local-setup.md) | Written |
| [Publishing the project page](publishing-the-project-page.md) | Written |
| [Running evaluations](running-evaluations.md) | Written |
| [Fetching SEC data](fetching-sec-data.md) | Written |
| [Ingesting filings](ingesting-filings.md) | Written |
| [Training models](training-models.md) | Written |
| [Create and change the Google Cloud deployment](deploy.md) | Written (deploys and rollbacks follow in Phase 8) |
| [Demo windows: start and stop the demo database](demo-windows.md) | Written |
| Rolling back a deploy | Written, in [Create and change the Google Cloud deployment](deploy.md#roll-back-by-hand) |
| [Load-test the deployed API](load-test.md) | Written; run once the deployment exists |
| [The nightly evaluation](nightly-eval.md) | Written |
| [The answer bandit and the daily canary](bandit-and-canary.md) | Written |
| [The search page's interleaving](search-page.md) | Written |
| Rotating secrets | Written, in [Create and change the Google Cloud deployment](deploy.md#replacing-the-qdrant-cloud-keys) (the Qdrant keys) and [Demo windows](demo-windows.md) (the facts reader's password, `--rotate`) |
| Handling an LLM provider outage | Phase 8 |
