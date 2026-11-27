> **Monorepo:** This backend now lives under `sherialab/backend/`. From the repository root use `docker compose --env-file backend/.env.docker ...` after running `backend/docker/setup-local.sh`. The original commands below still work when run inside `backend/`, and preserve the existing Docker Compose project and volumes. Production images are built from `backend/` in GitHub Actions; see [`../docs/PRODUCTION_DEPLOYMENT.md`](../docs/PRODUCTION_DEPLOYMENT.md).

# Sheria Africa backend — `datawise_gpt_docker`

## Project structure

```text
datawise_gpt_docker/
├── apps/                       Django applications, chatbot, legal search and marketplace
├── config/                     Django settings, routing, health checks and timing
├── utils/                      Shared utilities
├── constitution/               Bundled constitutional source assets
├── tests/                      Backend and regression tests
├── docker/
│   ├── entrypoint.sh           Container roles: init, api, worker
│   ├── setup-local.sh          Generate local-only environment secrets
│   ├── export-chroma.sh        Export persistent vector store as a portable archive
│   ├── import-chroma.sh        Import verified vector store to an empty volume
│   └── bench_http.py           Local endpoint benchmark
├── scripts/                    Existing deployment and maintenance scripts
├── Dockerfile                  Python runtime + test image stages
├── data/                       Host-only legal corpus source files (not built into image)
├── compose.yaml                PostgreSQL, Redis, API, worker, test and opt-in corpus jobs
├── requirements.docker.txt     Container-specific Python dependencies
├── requirements.txt            Historical non-Docker dependencies (retained)
├── .env.docker.example         Local container environment template
├── .dockerignore               Excludes secrets, caches, uploads, etc. from builds
├── .gitignore                  Excludes generated files from source control
├── README_LOCAL_DOCKER.md       Detailed local runtime/test instructions
├── README_CORPUS_DOCKER.md      Ingest, embed, validate, export/import workflow
├── PERFORMANCE_AUDIT.md        Analysis of identified performance hotspots
├── CHANGE_MANIFEST.md          Backend/frontend change inventory
└── README_BACKEND_LEGACY.md    Original backend setup documentation
```

## Run the backend locally

**Prerequisites:** Docker Engine with Compose v2, available port 8000,
Python 3 for local-secret generation, and preferably 6–8 GiB free RAM for
building and running CPU-only machine-learning dependencies. This is a
planning allowance, not a measured minimum requirement.

From the parent directory containing the extracted folder:

```bash
cd datawise_gpt_docker
./docker/setup-local.sh
vim .env.docker  # optional: add GROQ_API_KEY when testing live LLM answers

docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker build
docker compose --env-file .env.docker up -d
docker compose --env-file .env.docker ps
```

Verify:

```bash
curl -i http://127.0.0.1:8000/health/live/
curl -i http://127.0.0.1:8000/health/ready/
docker compose --env-file .env.docker logs --tail=100 api init worker
```

Run tests:

```bash
docker compose --env-file .env.docker --profile test run --rm tests
```

Stop safely (preserves database, media, and Chroma volumes):

```bash
docker compose --env-file .env.docker down
```

**Never use `down -v` unless you intend to delete local persisted data.**
`setup-local.sh` generates a new local-only `.env.docker` (gitignored).
Do not copy development secrets to production or commit `.env.docker`.

For **frontend connection, performance tests, troubleshooting, and deployment
cautions**, follow [README_LOCAL_DOCKER.md](README_LOCAL_DOCKER.md).

For **ingesting legal data into PostgreSQL, building Chroma embeddings locally,
validating corpus IDs and transferring the index to the server**, follow
[README_CORPUS_DOCKER.md](README_CORPUS_DOCKER.md).

## Scope and compatibility

- The existing Django Python modules, apps, migrations, HTTP API contracts and
  performance improvements are retained. No new database schema migration was
  introduced just to change the folder name.
- The Compose project name is **`datawise-gpt-docker`** to keep its local
  containers/volumes separate from the earlier `sheria-local` package.
- `sonar-project.properties` retains the application's original external
  SonarCloud project identifiers. Change these only if creating a distinct
  SonarCloud project, not merely a local working directory.
- This Compose configuration is a **local production-like validation stack**,
  not a public production deployment manifest. Review TLS, persistent data,
  secrets, managed Postgres, Redis and Kubernetes requirements before deployment.
- Automated static validation is not a substitute for a real Docker build and
  PostgreSQL-backed tests on your Ubuntu machine. A populated legal database,
  matching Chroma index, and Groq key are not bundled.

## Ingestion tuning (2026-11-17)

For permission preflight, per-file timing, optional `--bulk-cases` and PDF parse reuse, see [README_INGEST_PERFORMANCE.md](README_INGEST_PERFORMANCE.md).
