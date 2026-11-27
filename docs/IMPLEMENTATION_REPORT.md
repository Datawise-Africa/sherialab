# SheriaLab monorepo implementation report

**Assessment date:** 27 November 2026

**Source archives:** `sheria_ai_backend.zip` (Dockerized Django backend) and
`sheria-ai-ui.zip` (React Router frontend). Existing platform contract audited
against `platform-gitops(3).zip` provided earlier by the team.

## Delivered

- One clean, source-only private-repository-ready monorepo at `sherialab/`.
- Retained Django application code, app migrations, existing backend multi-stage
  Dockerfile (CPU PyTorch), Celery, Chroma code and local Compose stack.
- Retained full React Router 7 SSR app, `@netlify/vite-plugin-react-router`,
  pnpm lockfile, server cookie/session and `/bff/*` proxy implementation.
- Root Compose `include` pointing to unchanged backend stack and keeping local
  project name `datawise-gpt-docker` to preserve existing named volumes.
- Four new root GitHub Actions workflows: path-aware PR CI with stable required
  status, backend DOCR image build (SHA7), manual approved production GitOps
  dispatch, and manual approved Netlify SSR production publish.
- Root Dependabot setup, pull-request template and CODEOWNERS placeholder;
  component repositories' GitHub workflows removed to prevent duplicate or
  accidentally unauthorized releases.
- Updated frontend repository URL to `Datawise-Africa/sherialab`, published
  site URL default to `https://sherialab.com`, privacy link target, and Node
  baseline to 22.16 (needed for the pinned Netlify CLI 27.20.1).
- Documentation: local development; platform Kubernetes contract, production
  deployment, secrets, migration, DNS/cutover and rollback.
- Included standalone patch for `platform-gitops` that sets SheriaLab app PVC
  StorageClass to `do-block-storage-retain`; this patch is **not applied**.
- Added 10 Python standard-library repository contract tests and independent
  `scripts/validate-monorepo.py` for release assumptions.

## Preserved / not changed

- No Django database migrations were created or modified.
- No API endpoint or application business logic was deliberately replaced.
- No production database, Chroma dataset, private media, S3 bucket, Kubernetes
  workload, Netlify site or public DNS record was modified by this delivery.
- The original frontend SSR architecture and backend runtime target were kept.
- Existing backend local Docker Compose volume name remained unchanged. Stop
  the original stack before starting the reorganized root Compose stack.
- The frontend archive included a `.git` directory with object history,
  generated `.react-router` files and build output; **none** are in the new
  archive. The backend archive did not contain equivalent Git history. The new
  repository therefore starts with one clean initial commit unless the team
  later imports separately verified source history with `git filter-repo`.

## Source audit findings

1. **GitOps StatefulSet storage policy (P0):** app persistence had no explicit
   StorageClass. The Kubernetes default `do-block-storage` has Delete reclaim
   policy, whereas Chroma/media require protection. Apply included patch to
   platform GitOps *before* the application PVC is created.
2. **Worker-volume concern reassessed:** the current Celery tasks found in
   `backend/apps/marketplace/tasks.py` only send emails and query PostgreSQL;
   they do not use Chroma/media. No worker PVC mount patch was added, avoiding
   RWO multi-attach issues. New tasks must be reviewed for this assumption.
3. **SSR requires Netlify server functions (P0):** static `build/client`
   deployment alone is invalid; the Netlify Vite adapter was retained and the
   release workflow runs a Netlify build before deploy.
4. **Resource pressure (P0):** AI API requests 1536 MiB RAM and allows 3 GiB,
   while there are two 2 GB Kubernetes workers. Successful scheduling and safe
   inference/search memory behavior are not yet proven; inspect actual node
   allocatable resources and scale worker capacity if required.
5. **Production-only promotion exception (P0):** because staging app workloads
   are intentionally disabled, platform-gitops `deploy.yml` needs a manually
   approved `skip_staging_check=true` first release. This bypasses staging
   digest provenance. The new workflow verifies the target image exists and
   originates from a commit on `main` before dispatch, but digest recording and
   runtime imageID verification remain required at release time.
6. **Migration not yet executed (P0):** new `sheria` PostgreSQL database exists,
   but production source data/Chroma/media have not been copied. Staging-free
   testing must use protected access and approved data snapshots.
7. **Backup safety (P0):** PostgreSQL backup CronJob creation is confirmed by
   prior operator outputs, but no validated S3 backup and isolated restoration
   was supplied. Must pass before production cutover.
8. **Secrets split (P0):** PostgreSQL shared server admin secret stays in
   `platform-gitops`; SheriaLab's DB login and signing/encryption secrets stay
   in `SHERIA_AI_BACKEND_ENV_PRODUCTION`; Netlify uses its own SSR server
   secrets. `BFF_PROXY_SECRET` must be identical on both sides.
9. **Legacy documentation (P2):** frontend `RELEASE.md` and backend historical
   documents are preserved with monorepo guidance; their legacy standalone
   release workflows are intentionally disabled. Use root production runbook.
10. **GitHub App permissions (P0):** the production dispatch workflow requires
    the deployer GitHub App's `Actions: Write` permission on platform-gitops.
    Prior repository_dispatch setups may have had `Contents: Write` only.

## Verification performed in the artifact environment

| Check | Result |
|---|---|
| Source ZIP read and safe extraction | PASS |
| Omit `.git`, builds, dependencies, plain `.env` data | PASS |
| Python `compileall` for backend code | PASS |
| Root GitHub Actions YAML syntax (PyYAML BaseLoader) | PASS, 4 workflows |
| Compose/Dependabot YAML parsing | PASS |
| Repository contract test suite (`unittest`) | PASS, 10 tests |
| `scripts/validate-monorepo.py` | PASS |
| Literal PEM private-key header scan of included source | No matches |
| Django runtime tests with PostgreSQL and Redis | NOT RUN — Docker unavailable here |
| Docker image build/push to DigitalOcean | NOT RUN — Docker/DOCR credentials unavailable here |
| pnpm install, frontend typecheck/lint/tests/SSR build | NOT RUN — frontend dependencies not installed; no package install performed |
| Live GitHub Actions/Netlify/GitOps release | NOT RUN — new repository and secrets not connected |
| S3 backup and isolated restore | NOT RUN — requires authorized production environment |

Passing static checks is **not** proof the production application works. The
first GitHub CI run, artifact build and isolated end-to-end acceptance test are
mandatory gates before enabling live traffic.

## Required owner actions (in order)

1. Create private `Datawise-Africa/sherialab`, import this archive, and create
   `dev` from `main`; configure branch protection and the production environment.
2. Set scoped DOCR/Netlify/GitHub App secrets per `PRODUCTION_DEPLOYMENT.md`.
3. Apply/merge the included **platform-gitops PVC Retain patch** and review
   resources, TLS, migrations and secrets; GitOps remains the deployment owner.
4. Run new monorepo CI and resolve any real Docker/frontend test failures.
5. Inspect the source application's data, rehearse backup/restore, and agree to
   a source freeze/cutover plan; preserve existing encryption keys.
6. Verify the main image is in DOCR under the contract name, record digest.
7. Import coherent database/Chroma/media data and run the reviewed application
   migration + deployment, behind authorized testing access.
8. Release Netlify SSR frontend after API QA, monitor and retain old backend
   for rollback. Don't merge unrelated GitOps changes during cutover.
