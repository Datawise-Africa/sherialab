# SheriaLab local development and test guide

## Prerequisites

Ubuntu 22.04+ or equivalent Docker-capable OS, Docker Engine, Docker Compose V2.20+
(`include` support), Node 22.13+ (22.16 recommended), pnpm 9, Python 3 for local env generation. Building
the ML backend image needs substantial RAM/disk and downloads CPU-only PyTorch.
For Windows, use Docker Desktop + WSL2 and run these commands inside Ubuntu WSL.

## Docker data safety

The supplied `backend/compose.yaml` was named `datawise-gpt-docker`. The root
`compose.yaml` includes that original file and **keeps the same project name and
named volumes**. This is intentional. Existing local data is not included in the
source ZIP. Do not delete your old Compose volumes.

First inspect before starting anything if the old stack is still running:

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}'
docker volume ls | grep -E 'sheria|datawise-gpt' || true
```

From the new root:

```bash
./backend/docker/setup-local.sh
vim backend/.env.docker             # edit local settings only; never commit
docker compose --env-file backend/.env.docker config --quiet
docker compose --env-file backend/.env.docker build api
docker compose --env-file backend/.env.docker up -d
curl -i http://127.0.0.1:8000/health/live/
curl -i http://127.0.0.1:8000/health/ready/
```

If the original stack has the same name and volumes, stop the old processes
first (`docker compose --env-file .env.docker stop` in the old backend root).
Do not run old/new API containers writing the same Chroma SQLite store.
The source uses `init` to perform local migrations/collectstatic; the production
GitOps chart instead has its own migration hook. Don't run init against production.

Test:

```bash
docker compose --env-file backend/.env.docker --profile test run --rm -T tests
```

Frontend SSR (from `frontend/`):

```bash
corepack enable
corepack prepare pnpm@9.0.0 --activate
pnpm install --frozen-lockfile
cp .env.example .env
vim .env
pnpm typecheck
pnpm lint
pnpm test:run
pnpm build
pnpm dev
```

Expected local frontend vars: `VITE_API_BASE_URL=http://localhost:8000/api`,
`API_ORIGIN=http://localhost:8000`, `VITE_SITE_URL=http://localhost:3000`,
`SESSION_SECRET` and `BFF_PROXY_SECRET` generated only for local use (the latter
must match `backend/.env.docker`). The React Router frontend uses server
sessions and `/bff/*`; it is not a static-only SPA.

Stop without destroying volumes:

```bash
docker compose --env-file backend/.env.docker stop
```

For Chroma exports, from **inside `backend/`** use the legacy-preserving
`docker/export-chroma.sh` and `docker/import-chroma.sh` scripts. They assume a
stopped API/worker for consistency; exports can contain private legal data.
Never include the resulting dumps/tarballs in this repository.
