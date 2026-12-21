# Create and change the Google Cloud deployment

How the project, its foundations and its services come into being, and how to change them. The design is in [ADR-0031](../decisions/0031-google-cloud-topology.md); the Terraform is in [`infra/terraform/`](../../infra/terraform/README.md).

| | |
|---|---|
| Project | `filings-research-copilot` |
| Region | `asia-south1` (Mumbai) |
| gcloud configuration | `frc`, used by every command below; no other configuration is changed |
| Terraform state | `gs://filings-research-copilot-tfstate` (versioned) |
| Images | `asia-south1-docker.pkg.dev/filings-research-copilot/images/<service>:<commit>` |
| Budget | $10 a month (from $15 on 3 December 2026), measured before credits; emails at 50%, 90% and 100% of actual spend and at 100% of forecast |
| Spend cap | $5 a month of Cloud Run, before credits: at the cap every Cloud Run service pauses ([below](#the-cloud-run-spend-cap)) |

Everything here is done by the project owner. Terraform authenticates with the owner's gcloud login, so no key file exists.

## 1. The project, and the budget before anything else

Created once, with gcloud, in this order. The budget exists before any resource that can cost money.

```bash
gcloud config configurations create frc --no-activate
export CLOUDSDK_ACTIVE_CONFIG_NAME=frc          # this shell only
gcloud config set account <the owner's account>
gcloud config set project filings-research-copilot

gcloud projects create filings-research-copilot --name="Filings Research Copilot"
gcloud billing projects link filings-research-copilot --billing-account=<BILLING_ACCOUNT_ID>
gcloud services enable billingbudgets.googleapis.com cloudresourcemanager.googleapis.com \
    serviceusage.googleapis.com
gcloud billing budgets create --billing-account=<BILLING_ACCOUNT_ID> \
    --display-name="filings-research-copilot monthly" --budget-amount=15USD \
    --filter-projects=projects/<PROJECT_NUMBER> --calendar-period=month \
    --credit-types-treatment=exclude-all-credits \
    --threshold-rule=percent=0.5 --threshold-rule=percent=0.9 \
    --threshold-rule=percent=1.0 --threshold-rule=percent=1.0,basis=forecasted-spend
gcloud storage buckets create gs://filings-research-copilot-tfstate --location=ASIA-SOUTH1 \
    --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets update gs://filings-research-copilot-tfstate --versioning
```

The budget and the bucket are then adopted by Terraform with `import` blocks in `bootstrap/imports.tf`, written with the budget's ID (`gcloud billing budgets list --billing-account=<BILLING_ACCOUNT_ID>`).

## 2. Apply the bootstrap

```bash
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)   # see below: maybe minutes
export TF_VAR_billing_account=<BILLING_ACCOUNT_ID>                    # never committed

terraform -chdir=infra/terraform/bootstrap init
terraform -chdir=infra/terraform/bootstrap plan -out=bootstrap.tfplan
terraform -chdir=infra/terraform/bootstrap apply bootstrap.tfplan
```

**The token's life.** gcloud hands out the token it has cached, which may have only minutes left. Before a long apply (creating the database takes about 13 minutes), check what is left:

```bash
curl -s "https://oauth2.googleapis.com/tokeninfo?access_token=$GOOGLE_OAUTH_ACCESS_TOKEN" | jq .expires_in
```

**If an apply loses its token midway,** it fails with `401 Invalid Credentials`. It keeps the state it couldn't upload in `errored.tfstate` beside the configuration, and leaves its lock behind. With a fresh token:

1. Release the lock, using the ID that the next plan's error shows: `terraform force-unlock <ID>`.
2. Upload the kept state: `terraform state push errored.tfstate`.
3. Plan again. Resources whose creation was cut off are marked tainted and replaced.

This creates:

- the APIs;
- the image registry and the data bucket;
- workload identity federation for this repository's `main` branch;
- the service accounts and the empty secrets;
- the billing export's dataset.

The outputs give the values for the repository's variables (`GCP_WIF_PROVIDER`, `GCP_DEPLOYER_SA`, `GCP_REGISTRY`, `GCP_DATA_BUCKET`), set with `gh variable set`.

## 3. Add the secrets' values

Terraform creates every secret empty, so no value ever enters its state. A value goes in from a `.env` line without being printed:

```bash
grep '^CLOUD_GROQ_API_KEY=' .env | cut -d= -f2- | tr -d '\r\n' \
  | gcloud secrets versions add groq-api-key --data-file=-
```

| Secret | Read by | Value |
|---|---|---|
| `groq-api-key`, `cerebras-api-key` | `api` | The cloud's own keys; Cerebras only while the paid fallback is on (`paid_daily_usd` above 0, [ADR-0033](../decisions/0033-capped-paid-fallback.md)) |
| `langfuse-public-key`, `langfuse-secret-key` | `api` | The cloud's own Langfuse key pair |
| `qdrant-url`, `qdrant-read-api-key` | `api`, `mcp` | The cluster's endpoint and its read-only key |
| `qdrant-write-api-key` | `worker` | The cluster's read-write key |
| `sec-user-agent` | `worker` | The SEC EDGAR contact, sent only to sec.gov |
| `facts-url` | `api` | The `facts_reader` URL on the database's private address (step 4) |

Each service may read only its own secrets (`envs/prod/services.tf`). After a rotation, disable the old version: `gcloud secrets versions disable <version> --secret=<name>`.

The database's `postgres` user has no password, so nothing can sign in as it. The facts load and its grants reach the instance through Cloud SQL's Admin API (`gcloud sql import`), which needs none.

## The data bundle

The API image carries its data (ADR-0031), from a bundle in the data bucket. It holds:

- facts.db;
- the 84 corpus filings' pages;
- the index card and the corpus's metadata;
- FastEmbed's two model folders.

Build it again whenever any of these changes:

```bash
uv run poe bundle-data                                   # dist/api-data.tar.gz, about 100 MB
uv run poe bundle-data --upload filings-research-copilot-data   # once the bucket exists
```

The bucket keeps every bundle, however old: each deploy and each run of the evaluation fetch the one `infra/data-bundle.json` names. Once a deploy with a new bundle has passed, delete the old object by hand.

The archive is deterministic: the same data gives the same SHA-256, and so the same object name (`api-data-<hash>.tar.gz`). `infra/data-bundle.json` records the bundle the images are built from; commit it with the change that needs it. The deploy workflow downloads that object and checks its hash. It then builds the `api` and `mcp` images with `--build-context data=<the extracted bundle>`. Without that context, as in CI's checks and Docker Compose, the images hold no data.

## 4. Apply the environment

A revision can't start while a secret it reads has no version, and the `facts-url` secret needs the database's private address. So the database goes first, with the backups bucket the facts load reads its dump from:

```bash
export TF_VAR_alert_email=<where alerts go>    # never committed
terraform -chdir=infra/terraform/envs/prod init
terraform -chdir=infra/terraform/envs/prod apply \
    -target=google_sql_database_instance.facts -target=google_sql_database.facts \
    -target=google_storage_bucket_iam_member.sql_reads_backups
uv run poe load-facts-cloudsql     # writes the facts-url secret (demo-windows runbook)
uv run poe demo-down
terraform -chdir=infra/terraform/envs/prod plan -out=prod.tfplan
terraform -chdir=infra/terraform/envs/prod apply prod.tfplan
```

Cloud SQL can't create a stopped instance, so the instance is created running, and `demo-down` stops it once the facts are in. From then on Terraform ignores whether it runs.

The services start on Google's sample image; the first deploy replaces it. A deploy changes only the image, which Terraform ignores, and `demo-up` and `demo-down` change only whether the database runs, which it ignores too. So a plan right after either should say "No changes".

**Plan right before applying.** Because Terraform ignores the image, a saved plan carries the image each service had when it was made; applied after a deploy, it would roll the services back to those images, with no smoke test. Plan only when no CI or Deploy run is in progress, apply at once, and plan again if a deploy ran in between. While a rollback's pin is in place, the plan warns (`serving_latest`): route the service back to its latest revision first ([roll back by hand](#roll-back-by-hand)).

## Connect GitHub

After the bootstrap, set the repository's variables from its outputs. None of them is secret: the deploy reaches Google Cloud through workload identity federation.

```bash
for name in workload_identity_provider deployer_service_account registry data_bucket project_number; do
  terraform -chdir=infra/terraform/bootstrap output -raw "$name"; echo
done
gh variable set GCP_PROJECT_ID --body filings-research-copilot
gh variable set GCP_REGION --body asia-south1
gh variable set GCP_PROJECT_NUMBER --body <project_number>
gh variable set GCP_WIF_PROVIDER --body <workload_identity_provider>
gh variable set GCP_DEPLOYER_SA --body <deployer_service_account>
gh variable set GCP_REGISTRY --body <registry>
gh variable set GCP_DATA_BUCKET --body <data_bucket>
```

Setting `GCP_PROJECT_ID` switches deploys on. Until then CI skips them.

## How a release happens

[ADR-0032](../decisions/0032-continuous-deployment.md) sets out the design. On a push to `main` that changes what the images hold since the last deploy that succeeded, CI's deploy job waits for every check, then runs the [Deploy workflow](../../.github/workflows/deploy.yml). "What the images hold" means `src/`, the Dockerfile, `.dockerignore`, `pyproject.toml`, the lock, the router's examples, the results the UI shows, `data/reference/companies.csv` and `facts_descriptions.json`, or `infra/data-bundle.json` (`scripts/deploy_changes.py`).

- **Against the last deploy.** The push is compared with the commit of the newest `production` deployment that succeeded, not with the commit before the push. So a change whose own run never deployed (replaced while it waited, failed checks, a rolled-back deploy) goes out with the next push, whatever that push changed. When GitHub can't say, the push deploys.
- **One at a time.** On `main` a CI run never cancels the one in progress, so a rollout is never cut off. A newer push replaces a run that is still waiting, and its change deploys with the newer one.

1. **Access.** GitHub's OIDC token becomes an hour of `github-deployer`'s access. No key exists anywhere, and only the deploy job may ask for the token.
2. **The live commit.** Before anything is built, the deploy asks the live API which commit it runs (`/health`) and stops unless this commit holds it: a re-run keeps its run's commit, so re-running an old run would put older code live, and its smoke test would still pass. Deploy `main`'s latest commit instead. When the API can't say (it's down, or its commit isn't in the history), the deploy goes ahead with a warning, so a fix can always be deployed.
3. **Data.** The data bundle named in `infra/data-bundle.json` is fetched, and its SHA-256 is checked.
4. **Images.** `api` and `mcp` are built with the bundle, `ui` without it. Each is tagged with the commit and pushed.
   - **A start check:** the new API image is started on the runner, with its state in memory, and must answer `/health` before any revision rolls out. A file missing from the image stops the release here. The build loads the image into the runner's Docker as it pushes, so the check downloads nothing from the registry, whose egress is billed.
5. **Rollout.** `api`, then `mcp`, the worker and `ui` get a new revision, which takes all their traffic. Each service's traffic is noted first: the revisions serving it and their shares (`scripts/traffic_split.py`).
6. **Smoke tests:**
   - the private API reports this commit at `/health` and passes `/ready`;
   - the worker reports this commit;
   - the MCP server answers an MCP `initialize`;
   - the UI's health endpoint answers, and so does the page an idle tab goes to.
7. **Rollback.** If anything fails once the rollout has begun, or the run is cancelled (by hand, or at the job's 60-minute limit), each service's traffic goes back to exactly the revisions and shares that served it before, service by service. A service that can't be moved back doesn't stop the others; the step then fails and names it, to move by hand ([below](#roll-back-by-hand)).

To deploy without such a change, run it by hand: Actions → Deploy → Run workflow, on `main`.

## Roll back by hand

A rollback moves traffic to an earlier revision; nothing is rebuilt.

```bash
gcloud run revisions list --service=api --region=asia-south1
gcloud run services update-traffic api --to-revisions=<revision>=100 --region=asia-south1
```

The next deploy sends the traffic to the newest revision again. To do that by hand, run `gcloud run services update-traffic api --to-latest --region=asia-south1`. Until then the service is pinned, and every Terraform plan warns about it: don't apply `envs/prod` over a pin, since the new revision would get no traffic.

## Qdrant Cloud

The doc agent's collection is copied from the local Qdrant to the free cluster. The cluster's address and its read-write key come from `.env`'s `CLOUD_QDRANT_URL` and `CLOUD_QDRANT_API_KEY`; the services get their keys from Secret Manager. To replace the keys, see [Replacing the Qdrant Cloud keys](#replacing-the-qdrant-cloud-keys).

```bash
uv run poe copy-collection --snapshot-to filings-research-copilot-backups
```

The copy recreates the collection with the local one's vector settings and payload indexes, then upserts every point in batches. A copy that already holds every point is left alone; an interrupted one finishes on the next run. With `--snapshot-to`, it then takes a snapshot of the copy on the cluster, keeps it in the backups bucket under `qdrant/`, and deletes it from the cluster's small disk. The backups bucket has no age rule, since its newest snapshot and dump may be the only copies; delete superseded ones by hand.

The free cluster is suspended after a week without use and deleted after four. The scheduler's weekly call to the API's readiness check reads the collection, which keeps the cluster in use. **If the cluster was suspended,** resume it in Qdrant Cloud's console. **If it was deleted:**

1. Create a new free cluster and its two keys (read-only and read-write).
2. Update `CLOUD_QDRANT_URL` and both keys in `.env`.
3. Run `copy-collection` again, from the local Qdrant, or upload the latest snapshot from the backups bucket through the cluster's `POST /collections/fb_page_bge-small/snapshots/upload`.
4. Load the secrets again (step 3).

## Costs

- **Idle:** everything scales to zero and the database is stopped, so an idle month should cost about $3 to $4, mostly the database's 10 GB of storage ([ADR-0031](../decisions/0031-google-cloud-topology.md)).
- **The paid fallback:** at most $0.50 a day on Cerebras when Groq refuses ([ADR-0033](../decisions/0033-capped-paid-fallback.md)), billed by Cerebras, so Google's budget doesn't see it. The API logs each paid call as `llm.paid_fallback`, with its cost. To turn it off, set `paid_daily_usd = 0` in `envs/prod` and apply.
- **If a budget email arrives:** check whether the database was left running (the dashboard's "Demo database up" tile), then Cloud Run's request counts.
- **The spend cap** pauses Cloud Run at $5 a month ([below](#the-cloud-run-spend-cap)).

## The Cloud Run spend cap

A second budget, made on 3 December 2026, is a **spend cap**: when Cloud Run's estimated cost in a calendar month reaches $5, at list prices before credits, every Cloud Run service in the project pauses (UI, MCP server, API and worker answer with errors) until the cap is lifted or the month ends. Its emails go out at 50%, 80% and 100%. Today's Cloud Run use is about $0.38 a month before credits, so only a burst of traffic reaches it. Enforcement takes minutes, and spending past the cap is still billed.

Terraform's Google provider can't manage spend caps yet, so it is made with the Cloud Billing Budget API (it needs the billing account's administrator; `152E-C115-5142` is Cloud Run in the billing catalog):

```bash
BA=<billing account id>; TOKEN=$(gcloud auth print-access-token)
curl -s -X POST "https://billingbudgets.googleapis.com/v1/billingAccounts/$BA/budgets" \
  -H "Authorization: Bearer $TOKEN" -H "x-goog-user-project: filings-research-copilot" \
  -H "Content-Type: application/json" -d '{
    "displayName": "filings-research-copilot Cloud Run spend cap",
    "budgetFilter": {"projects": ["projects/499690143794"], "services": ["services/152E-C115-5142"],
                     "creditTypesTreatment": "EXCLUDE_ALL_CREDITS", "calendarPeriod": "MONTH"},
    "amount": {"specifiedAmount": {"currencyCode": "USD", "units": "5"}},
    "thresholdRules": [{"thresholdPercent": 0.5}, {"thresholdPercent": 0.8}, {"thresholdPercent": 1.0}],
    "notificationsRule": {"enableProjectLevelRecipients": true},
    "spendCap": {"inputState": "CONFIGURED"}}'
```

**If it trips:** find the cause first (the dashboard's request counts), then lift it in the console (Billing → Budgets & alerts → the cap → Lift spend cap), or with a `PATCH` of `spendCap.inputState` to `AWAITING_NEXT_PERIOD` (`?updateMask=spendCap.inputState`). The services can take up to an hour to answer again. A cap resets by itself on the first of the month.

## Replacing the Qdrant Cloud keys

Create the new keys before you delete the old ones, so search stays up:

1. In Qdrant Cloud's console, create a read-only key and a read-write key for the cluster, each with an expiry.
2. Put them in `.env`: `CLOUD_QDRANT_READ_API_KEY` (read-only) and `CLOUD_QDRANT_API_KEY` (read-write).
3. Add each one as a new version of its secret, `qdrant-read-api-key` and `qdrant-write-api-key`, as in [step 3](#3-add-the-secrets-values), without printing it.
4. Run the Deploy workflow by hand ([How a release happens](#how-a-release-happens)) and watch it. A running instance keeps the key it read at start; the new revisions read the latest version. A run of the evaluation reads the latest version each time, so it needs nothing.
5. Check that the API's `/ready` reports Qdrant as OK, and that the MCP server's `search_filings` returns passages.
6. Delete the old keys in the console, then disable the old secret versions.

**If the old keys may have leaked,** delete them first instead. The cluster then refuses every request with HTTP 403 until step 5, so the doc and hybrid questions can't search, and the API's `/ready` fails. Disable the weekly run until search works again (`gh workflow disable nightly.yml`, later `enable`), or it records a false regression. Then compare the collection with the local copy:
- the exact point count;
- every point's id and payload against the local chunk files (a point's id comes from its chunk's content hash);
- a sample of passages re-embedded and compared with the stored vectors.

If anything differs, delete the collection on the cluster, then restore it as for a deleted cluster ([Qdrant Cloud](#qdrant-cloud), step 3). Delete it first, because `copy-collection` leaves alone a collection that already holds as many points as the local one.
