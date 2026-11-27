# SheriaLab — Datawise Africa

Private full-stack monorepo for **SheriaLab** legal research, chat and legal services.

This is a source-level harmonization of the supplied Dockerized Django backend and
React Router 7 SSR frontend. Its goal is to allow two independent components to be
built, tested and released while sharing code review and infrastructure contracts.

## Layout

```text
backend/              Django 5, DRF, Celery, ChromaDB; Docker image + local Compose
frontend/             React Router 7 SSR, TypeScript, pnpm 9; Netlify adapter
.github/workflows/    Scoped CI, DOCR image publication, reviewed prod releases
compose.yaml          Local Docker Compose entrypoint (includes backend/compose.yaml)
deploy/                Platform GitOps contract and acceptance notes
docs/                  Local testing, migration, secrets and production deployment
scripts/               Offline contract validator
```

## Start locally (Ubuntu / Docker Compose V2)

Keep the existing `datawise-gpt-docker` Compose project name: its named volumes may
contain the only available copy of your Postgres database, Chroma embeddings and
user uploads. **Never use `docker compose down -v` in this project.**

```bash
# From the new monorepo root:
./backend/docker/setup-local.sh
vim backend/.env.docker               # Optional local-only GROQ_API_KEY

docker compose --env-file backend/.env.docker config --quiet
docker compose --env-file backend/.env.docker build api
docker compose --env-file backend/.env.docker up -d
curl -fsS http://127.0.0.1:8000/health/live/
curl -fsS http://127.0.0.1:8000/health/ready/
```

In another terminal:

```bash
cd frontend
corepack enable
corepack prepare pnpm@9.0.0 --activate
pnpm install --frozen-lockfile
cp .env.example .env
# Edit .env for localhost (frontend VITE_API_BASE_URL; server API_ORIGIN)
pnpm dev
```

Open <http://localhost:3000>. `frontend/.env` is a *local-only* env file, not for
GitHub or container images.

Stop containers without deleting storage:

```bash
docker compose --env-file backend/.env.docker stop
```

If you are migrating from an existing standalone Docker installation, read
[`docs/LOCAL_DEVELOPMENT.md`](docs/LOCAL_DEVELOPMENT.md) first. Don't run the old
and new Compose projects concurrently against the same named volumes.

## Verify

```bash
python3 scripts/validate-monorepo.py
python3 -m compileall -q backend
# Backend Docker integration tests (build pulls CPU Torch; large first download)
docker compose --env-file backend/.env.docker --profile test run --rm -T tests
# Frontend:
(cd frontend && pnpm typecheck && pnpm lint && pnpm test:run && pnpm build)
```

GitHub Actions CI selectively runs backend/frontend checks when their paths change,
with one stable `Required checks` result for branch protection.

## Branches and deployments

- `feature/*`, `fix/*`, `hotfix/*`: PR into `dev` (normally).
- `dev`: integration and Docker image publication; **no staging Kubernetes workload** currently, to conserve DigitalOcean resources.
- `main`: reviewed release branch; backend images are pushed to DOCR with Git SHA tags, **not automatically deployed**.
- GitOps deployment of backend to `production` is explicit and protected. Frontend
  Netlify production deployment is separately authorized. This protects the live
  application throughout the database/Chroma migration.

**API:** `https://api.sherialab.com` (DigitalOcean Kubernetes ingress)

**Frontend target:** `https://sherialab.com` (Netlify; confirm site/domain before cutover)

**Image:** `registry.digitalocean.com/datawise/sheria-ai-backend:<sha7>`

Production uses central `Datawise-Africa/platform-gitops` (`sheria-ai-backend`
chart/app), shared production PostgreSQL `sheria` database, Redis, and retained
Chroma/media volume. Platform resources are **not** managed from this repository.

Read in order:

1. [`docs/IMPLEMENTATION_REPORT.md`](docs/IMPLEMENTATION_REPORT.md) — exact changes, tests and caveats.
2. [`docs/LOCAL_DEVELOPMENT.md`](docs/LOCAL_DEVELOPMENT.md) — local setup and preserving old volumes.
3. [`docs/PRODUCTION_DEPLOYMENT.md`](docs/PRODUCTION_DEPLOYMENT.md) — GitHub/Netlify/DOCR/GitOps setup and release.
4. [`docs/DATA_MIGRATION.md`](docs/DATA_MIGRATION.md) — consistency, backups, Chroma, media and rollback.
5. [`deploy/PLATFORM_GITOPS_REVIEW.md`](deploy/PLATFORM_GITOPS_REVIEW.md) — changes and checks required in the separate platform repo.

## Secrets and user data

Only `.env.example` templates belong in Git. Real credentials remain in an approved
secrets manager, scoped GitHub Actions Secrets (app release credentials), Netlify
server environment and `platform-gitops` application dotenv secrets. Source ZIPs'
`.git`, generated builds, backups and corpus uploads were deliberately excluded.
See [`docs/PRODUCTION_DEPLOYMENT.md`](docs/PRODUCTION_DEPLOYMENT.md).


## Centralized CI and container registry publishing

No DigitalOcean or GitHub App secrets are configured in this repository. Every PR/push to `dev`/`main` runs real Django and React Router checks; `platform-gitops` centrally validates successful CI and publishes immutable backend images using its own credentials. Production releases remain manual. See [docs/CENTRAL_PUBLISHING.md](docs/CENTRAL_PUBLISHING.md).
