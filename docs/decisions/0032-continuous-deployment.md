# ADR-0032: Deploy from GitHub Actions without keys, prove the new revision serves, and roll back a release that fails or is cancelled

- **Status:** Accepted
- **Date:** 2026-10-28
- **Phase:** 8

## Context

[ADR-0031](0031-google-cloud-topology.md) puts the copilot on Cloud Run as four services built from one Dockerfile. The API's image carries a data bundle that isn't in the repository. The definition of done asks for deploys through GitHub Actions with no stored keys. Terraform owns the services' configuration and ignores their images, so something else has to build the images, roll them out, and tell a good release from a bad one.

The constraints:

- **No laptop builds.** The laptop has under a gigabyte of free memory, so images can't be built there.
- **A public repository.** Nothing in it may unlock the cloud.
- **A demo that must not break silently.** A release that starts but can't answer has to be caught and undone without a person watching.

## Options considered

| Option | For | Against |
|---|---|---|
| Cloud Build triggers | Google's own; no credentials leave the cloud | A second CI system beside GitHub Actions; the data bundle and the checks would live in two places |
| `gcloud run deploy --source` from the laptop | Simple | Builds on Cloud Build from the laptop's working tree, so not from a reviewed commit; no checks before it |
| Terraform sets the image | One tool for everything | Every release becomes an infrastructure change; a plan would fight each deploy |
| **GitHub Actions, keyless, after CI's checks on main** | The same checks gate every release; workload identity federation stores no key; the commit is built and tagged by its SHA | The deploy workflow has to manage rollbacks itself |
| Canary releases (traffic split by percent) | Limits a bad release's reach | With one instance and a handful of visitors a day, a split shows nothing; it doubles the release's steps |

## Decision

**When a release happens.** After CI's checks pass on `main`, a deploy runs if the push changed what the images hold:

- `src/`, the Dockerfile, `.dockerignore`, `pyproject.toml`, `uv.lock`;
- the router's examples or the evaluation results the UI shows;
- `data/reference/companies.csv` and `facts_descriptions.json`, which the services read at start (added on 2026-12-03);
- `infra/data-bundle.json`.

Since 3 December 2026 the push is compared with the commit of the newest `production` deployment that succeeded (`scripts/deploy_changes.py`), not with the commit before it, so a change whose own run never deployed goes out with the next push. The Deploy workflow can also run by hand. The job is skipped until the deployment exists, which the repository variable `GCP_PROJECT_ID` signals. On `main` a run never cancels the one in progress, so a rollout is never cut off; a newer push replaces a run that is still waiting, and its change deploys with the newer one.

**The steps:**

1. **Keyless access.** GitHub's OIDC token becomes an hour of the `github-deployer` account's access through workload identity federation. The provider accepts only this repository and `main` ([guide](../concepts/workload-identity-federation.md)). Only the deploy job may ask for the token.
   - Added on 2026-12-03: before anything is built, the deploy asks the live API which commit it runs and stops unless this commit holds it. A re-run keeps its run's commit, so re-running an old run's deploy would put older code live, and its smoke test would still pass. When the API can't say, the deploy goes ahead with a warning, so a fix can always be deployed.
2. **The data bundle.** The workflow fetches the bundle that `infra/data-bundle.json` names and checks its SHA-256. A different file fails the release.
3. **The images.** `api` and `mcp` are built with the bundle as the `data` build context; `ui` is built without it. Each is tagged with the commit's SHA and carries it as `GIT_SHA`. Layers are cached in GitHub Actions' cache.
   - Added on 2026-11-02, after the first deploy stopped at start: the new API image must start on the runner and answer `/health` before anything rolls out.
4. **The rollout:** `api` first, since the others call it, then `mcp`, then `ui`. Each service's previous revision is recorded first: since 3 December 2026, the revisions serving its traffic and their shares (`scripts/traffic_split.py`), not its latest ready revision, which after a rollback is the build it rejected. Each update sends all traffic to the latest revision, which also undoes an earlier rollback's pin.
5. **The smoke tests:**
   - the private API's `/health` must report this commit, called with an ID token for its deterministic address;
   - its `/ready` must pass, which reads the facts database, the pages, Qdrant with its key and Firestore;
   - the MCP server must answer an MCP `initialize`;
   - the UI's health endpoint must answer.
6. **The rollback.** If any step after the rollout fails, every service's traffic goes back to the revision it replaced. Since 3 December 2026 that also happens when the run is cancelled once its rollout has begun, by hand or at the job's 60-minute limit; each service goes back to exactly the revisions and shares that served it before, service by service, even when another's rollback fails, and the step fails naming any service to move by hand.

## Consequences

- **A release is a commit.** The running revision reports the commit it was built from, and the registry tags images by SHA. Rolling back by hand is moving traffic to an earlier revision ([runbook](../runbooks/deploy.md)).
- **What may deploy.** Only `main`, after every check, through a GitHub environment named `production`, can deploy. Forks and branches are refused at the token exchange.
- **What isn't redeployed.** A push that changes only docs or Terraform doesn't redeploy. A failed release stays rolled back until the next push, or a manual run; since the filter compares with the last deploy that succeeded, the next push deploys the failed release's change with its own, whatever it changed.
- **What CI needs.** Seven repository variables, none of them secret: `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER`, `GCP_REGION`, `GCP_WIF_PROVIDER`, `GCP_DEPLOYER_SA`, `GCP_REGISTRY` and `GCP_DATA_BUCKET`. The deployer account may also call the API and the worker, for the smoke tests.
- **The worker** is part of the rollout: its image is the API's, started as the worker, and its `/health` must report the commit too.

## References

- [google-github-actions/auth](https://github.com/google-github-actions/auth): OIDC access and ID tokens.
- Cloud Run: [rollbacks and traffic migration](https://cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration).
- Docker: [named build contexts](https://docs.docker.com/build/building/context/#named-contexts).
- [ADR-0031](0031-google-cloud-topology.md); [deploy runbook](../runbooks/deploy.md).
