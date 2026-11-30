> **Updated Nov 27 2026:** The previous per-app image and production deployment workflows have been retired. For the new credential-centralized CI, registry publishing and release instructions, use [CENTRAL_PUBLISHING.md](CENTRAL_PUBLISHING.md) and the matching `platform-gitops` publish workflow. Historical references to `DOCR_PUSH_TOKEN`/`backend-image.yml` below are superseded.

# SheriaLab production-only deployment — operator runbook

This is the authority for deployments of this monorepo, using the existing
`Datawise-Africa/platform-gitops` k3s cluster. No staging workloads are deployed
for SheriaLab at present, due to two small worker nodes. The production-only
exception to the GitOps staging promotion guard is **manual and approved**.

## 1. Set up the new private GitHub repository

Create private `Datawise-Africa/sherialab`. Import the **source-only** archive,
not the original ZIPs' `.git` objects or generated builds. Initialize locally:

```bash
unzip sherialab-monorepo.zip -d /path/to/workspace
cd /path/to/workspace/sherialab
git init -b main
git add .
git commit -m 'chore: harmonize SheriaLab monorepo and delivery workflows'
git remote add origin git@github.com:Datawise-Africa/sherialab.git
git push -u origin main
git switch -c dev
git push -u origin dev
```

Do not force-push an existing populated repository. Enable GitHub Actions and
branch protection: PR required on both branches, approvals, resolved discussions,
and status check `Required checks`. Protect `main` from direct pushes and ensure
production GitHub Environment is restricted to `main` with reviewers when your
GitHub plan supports it. If the repo is initially empty, initialize only once.

## 2. GitHub Secrets and variables (new monorepo)

| Scope | Name | Usage |
|---|---|---|
| Repository secret | `DOCR_PUSH_TOKEN` | Scoped DigitalOcean registry push token, **not** the cluster read-only pull config |
| Repository variable | `REGISTRY` | `registry.digitalocean.com/datawise` (workflow checks exact value) |
| Production environment secret | `DEPLOYER_PRIVATE_KEY` | Approved GitHub App key for dispatching central GitOps workflow |
| Repository or production env variable | `DEPLOYER_CLIENT_ID` | GitHub App client ID installed on `platform-gitops` |
| Production environment secret | `NETLIFY_AUTH_TOKEN` | Netlify token scoped to deploying approved site |
| Production environment secret | `NETLIFY_SITE_ID_PRODUCTION` | Netlify site ID for the real SSR frontend |

The deployer GitHub App installation must have **Actions: Write** on
`platform-gitops` to invoke its `workflow_dispatch` endpoint. If current App
has only Contents write, request the permission upgrade and installation owner
approval. GitHub Actions backend production workflow has a manual request and
production environment approval; it is never triggered by an ordinary PR merge.

Do **not** copy `POSTGRES_ENV_PRODUCTION` or `SHERIA_AI_BACKEND_ENV_PRODUCTION`
into this application repository. They belong in the central **platform-gitops**
Actions secrets; GitOps applies them into the production Kubernetes namespace.

## 3. Netlify configuration — React Router server rendering

The frontend uses React Router 7 SSR with sessions and `/bff/*` server routes.
The supplied `@netlify/vite-plugin-react-router` adapter is preserved, and
`frontend/netlify.toml` is located in that application directory. Avoid deploying
only `build/client`, because the SSR handler, proxy and session routes would
be missing. The approved workflow uses Node 22.16 (Netlify CLI 27.20.1 requires Node >=22.13) and runs Netlify CLI with `--build --prod` from
`frontend/` and publishes Netlify's generated server functions as well.

Create or identify the real production Netlify site. In its settings, configure
these values, restricted to the appropriate runtime and build contexts:

| Netlify variable | Production value / action |
|---|---|
| `VITE_API_BASE_URL` | `https://api.sherialab.com/api` (public, build time) |
| `VITE_SITE_URL` | `https://sherialab.com` (public, build time) |
| `VITE_APP_NAME` | `Sheria Lab` |
| `API_ORIGIN` | `https://api.sherialab.com` (server only) |
| `SESSION_SECRET` | Existing authorized session signing secret or planned rotation (server only) |
| `BFF_PROXY_SECRET` | **Same value** as backend `BFF_PROXY_SECRET` (server only) |
| `FEATURE_MARKETPLACE` | approved feature state (server only) |
| `VITE_NOINDEX` | `true` for previews, unset/`false` for actual production |

Never prefix private server secrets with `VITE_` or put them in a public
repository. Ensure Netlify has them at build/function runtime, not merely in the
CI runner's shell. If linking Git for builds directly, set Netlify package/base
directory to `frontend`; **disable its independent automatic production deploys**
so the production GitHub workflow remains the sole deployment owner. Some Netlify
plans restrict deploying organization-owned private repositories; CLI publishing
is the planned workflow, subject to validating the site's account/plan.

## 4. Build the backend once and publish an immutable tag

The `.github/workflows/backend-image.yml` workflow builds **only `backend/`**
and publishes:

```
registry.digitalocean.com/datawise/sheria-ai-backend:<main-commit-sha7>
```

Image tag and digest are recorded in its GitHub Actions summary. It uses
`backend/Dockerfile`'s `runtime` target, runs as numeric UID 10001, and includes
Celery and Gunicorn in one image. Production does not need the frontend bundle
inside the backend image. Avoid replacing a published tag with different bytes.

On `main`, wait until CI and the image job both succeed before release.
Merge commits create a new SHA, so use the **actual main image tag**, not an
outdated dev tag. The production GitOps staging guard is intentionally bypassed
through an approved manual exception; unlike its staging-based path, this does
not automatically pin the recorded staging digest. Record and verify the digest
in the release notes and GitOps Deployment Pod `imageID` after rollout.

## 5. Production infrastructure checks BEFORE first application rollout

```bash
# From platform-gitops, with active admin SSH tunnel:
kubectl get nodes -o wide
kubectl describe nodes | sed -n '/Allocated resources:/,/Events:/p'
kubectl get pods,pvc,svc -n production
kubectl get cronjob postgres-backup -n production
helm status postgres -n production
helm status redis -n production
kubectl get secret sheria-ai-backend-env -n production  # before deploy: may be missing
```

Verify: `sheria` database and role exist, TCP auth succeeds, Redis responds,
backup upload **and a restore rehearsal** succeed, and worker memory is
sufficient. A default 2 GiB Kubernetes node may be unable to accommodate the
production AI API's 1536 MiB request plus worker and system processes. Increase
capacity when required; do not disable memory checks or lower requests blindly.

The secret `SHERIA_AI_BACKEND_ENV_PRODUCTION` (in **platform-gitops**, not here)
requires the original `SECRET_KEY`, `FIELD_ENCRYPTION_KEY`, application
`DB_PASSWORD` for role `sheria`, S3 bucket credentials, email credentials,
`GROQ_API_KEY`, and `BFF_PROXY_SECRET`. The key used by Netlify BFF must match.
Preserve encryption/signing keys during data migration. Nonsecret values in
`apps/sheria-ai-backend/production.yaml`: `ALLOWED_HOSTS=api.sherialab.com`,
frontend `https://sherialab.com`, correct CORS/CSRF and existing S3 bucket.
Review `deploy/PLATFORM_GITOPS_REVIEW.md` before first deploy.

**Do not send live frontend traffic to the new cluster until the final data
transfer and acceptance tests succeed.** Verify that the live Netlify site is
not already using `api.sherialab.com` after DNS changes.

## 6. Approved production deployment

After the tested source database + Chroma/media have been restored and verified
(see `docs/DATA_MIGRATION.md`), a production approver may run the `Backend
production release (approved)` workflow from `main`, specifying its existing
7-hex image tag and `RELEASE_PRODUCTION`. It calls the existing **central**
`platform-gitops` Actions `deploy.yml` with `skip_staging_check=true`.

Alternatively an authorized platform operator may manually dispatch in
`platform-gitops` (same exception):

```bash
gh workflow run deploy.yml -R Datawise-Africa/platform-gitops --ref main \
  -f app=sheria-ai-backend -f environment=production \
  -f tag=<verified-sha7> -f skip_staging_check=true
```

A successful dispatch means **requested**, not deployed. Monitor the central
run, verify Helm `deployed`, Pods Ready, migration job status, no restart/OOM,
PVC Bound, Celery working, and image digest. Helm rollback on install failure
can leave PVCs and schema changes behind; never delete them to force a retry.
The app's PVC must use `do-block-storage-retain` (see platform review).

## 7. Acceptance and cutover

- Test TLS (`curl -I https://api.sherialab.com/health/live/`), Host, readiness,
  DB and Redis. Check Django `/health/live/` and `/health/ready/` return 200.
- Verify accounts/auth, legal search relevance vs a source baseline, Chroma
  collection/row counts, private files, S3 chat documents, email/Celery tasks.
- Test Netlify SSR deep links, session/cookie behavior, `/bff/` calls and
  signed-in vs anonymous quotas. Check `BFF_PROXY_SECRET` matches both services.
- Freeze source writes, capture final consistent PostgreSQL/Chroma/media
  snapshot, restore final changes, validate checksums, migrate and smoke-test.
- Release the frontend with the approved `Frontend production release` workflow
  (`RELEASE_FRONTEND`) only after QA; do not have Git-connected Netlify deploys
  concurrently. Check DNS, frontend API base URL and rollback instructions.
- Monitor CPU/memory, PostgreSQL, Redis, Celery and 4xx/5xx for a defined
  observation window. Keep the old source environment unchanged for rollback.

### Rollback

Frontend: deploy the prior known-good Netlify artifact/config to the original
backend endpoint. Backend: redeploy a known-good *immutable digest* by reviewed
GitOps release. **Do not roll back an irreversible migration blindly**; preserve
separate source data backups and a recovery plan before changes.

Never restore a DB dump over a populated production database; rehearse with a
new, isolated database/instance, and use maintenance controls for final cutover.
