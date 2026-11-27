# Sheria Africa backend — local production-like Docker validation

The React Router frontend **stays on Netlify**. Only Django and its supporting
services are containerized. This Compose file is a **local validation stack**,
not a public production manifest: it deliberately runs HTTP on loopback and
keeps secrets outside the image.

## Prerequisites

- Docker Engine and the Compose v2 plugin (`docker compose version`)
- Prefer at least **6–8 GiB free RAM** while building/running CPU-only PyTorch,
  Django, Celery, PostgreSQL and Redis. This is a conservative planning estimate,
  not a measured minimum.
- Internet on first image build for CPU PyTorch and Python wheels; first model
  query downloads `all-MiniLM-L6-v2` into a persistent Hugging Face cache.
- Local ports `8000` (backend) and optionally `3000` (Netlify frontend dev) available.

## Step 1: Generate private local environment values

```bash
cd datawise_gpt_docker            # directory containing compose.yaml
./docker/setup-local.sh          # creates .env.docker (never commit/share)
vim .env.docker
```

`setup-local.sh` creates local-only secret material, including a Fernet-format
field key, without copying any uploaded `.env` file. To test actual chat, set
`GROQ_API_KEY`. In local mode the `EMAIL_BACKEND` is the console backend,
so tests do **not** send real emails. Do not reuse these keys with production
or a production database.

## Step 2: Build and start

```bash
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker build
docker compose --env-file .env.docker up -d
docker compose --env-file .env.docker ps
docker compose --env-file .env.docker logs --tail=100 api init worker
```

The one-off `init` container waits for PostgreSQL and Redis, then runs Django
migrations and `collectstatic`. The API and worker wait for `init` to succeed.
The API uses Gunicorn `gthread` (default: 1 process × 4 threads), not Django's
development server. `DEBUG` is disabled. Metrics and application logs go to
container stdout. Adjust worker/thread counts only after measuring RAM and
real concurrent requests.

## Step 3: Health, API and migrations

```bash
curl -i http://127.0.0.1:8000/health/live/
curl -i http://127.0.0.1:8000/health/ready/
curl -i http://127.0.0.1:8000/api/chatbot/stats/
curl -i 'http://127.0.0.1:8000/api/chatbot/search/cases/?page=1&page_size=10'
curl -i 'http://127.0.0.1:8000/api/marketplace/search/?page=1'
docker compose --env-file .env.docker exec api python manage.py check
docker compose --env-file .env.docker exec api python manage.py showmigrations
```

`/health/live/` checks the Django process; `/health/ready/` checks PostgreSQL
and the configured Redis cache. An empty case-law response is expected until
there are records in the local PostgreSQL database. A healthy API alone does
not prove RAG retrieval works.

The `Server-Timing: django;dur=...` header estimates Django processing for
normal responses. For streaming chat, it does *not* measure the duration of
subsequent SSE token generation. Gunicorn access logs include request duration.

## Step 4: Run the full PostgreSQL-backed tests

```bash
docker compose --env-file .env.docker --profile test run --rm tests
docker compose --env-file .env.docker --profile test run --rm tests \
  pytest -q tests/test_performance_hotpaths.py tests/test_case_search.py tests/test_marketplace_discovery.py
```

The test image installs pytest, pytest-django and pytest-cov. Its settings
use a separate `test_sheria_local` PostgreSQL database, in-memory cache, eager
Celery tasks, and non-sending email backend. Check the exit code; do not treat
passing migrations or syntax checks as equivalent to a passing Django test suite.

## Step 5: Existing legal corpus and AI responses

These uploaded archives do **not** include a populated PostgreSQL database
or the existing Chroma index. For meaningful chat tests you need a **sanitized
or approved backup** of the matching Postgres data **and** the vector index.
They are logically paired: a vector hit references a case/provision row ID.
If only one is restored, legal retrieval may be empty or inaccurate.

- Chroma persists at `/srv/app/chroma_db` in the `sheria_chroma` named volume;
  fresh deployments start empty. If rebuilding from approved source data, use
  the repository's `ingest_cases` and `build_embeddings` management commands
  **after reading their options and data-destructive behavior**. Do not run
  these against a production database by mistake.
- The Hugging Face model cache persists at `/home/app/.cache/huggingface`.
- A working external Groq key and network connectivity are required to test
  model response generation and the streaming user experience.

Read-only status check:

```bash
docker compose --env-file .env.docker exec api python manage.py legal_corpus_status
```

Test conversations, source cards, citations, follow-up messages, attachments,
streaming and anonymous quotas with **synthetic legal questions/documents**.
Do not copy identifiable real client data into local containers.

For the complete first-time pipeline (`data/` → Postgres → Chroma), the
optional `ingest` and `embed` Docker jobs, and local Chroma export/import,
follow **[README_CORPUS_DOCKER.md](README_CORPUS_DOCKER.md)**. Do not build
embeddings by default on a resource-constrained production host: prepare a
matching corpus/index pair on a separate machine instead.

## Step 6: Run the frontend locally, unchanged in deployment topology

In a second terminal, in the **separate** `sheria-ai-ui` directory:

```bash
nvm install 22
nvm use 22                       # prefer Node 22.22+ if required by dependencies
corepack enable
pnpm install --frozen-lockfile
cp .env.example .env
vim .env
```

Set the frontend env file to at least:

```env
VITE_SITE_URL="http://localhost:3000"
API_ORIGIN="http://127.0.0.1:8000"
SESSION_SECRET="<generate-and-keep-a-stable-random-local-secret>"
BFF_PROXY_SECRET="<copy-the-value-from-backend-.env.docker>"
```

Run the frontend with these variables exported so server-side `process.env`
reads them reliably:

```bash
set -a
. ./.env
set +a
pnpm dev
```

Browse `http://localhost:3000/`. The browser calls same-origin `/bff/*`, and
the React Router server forwards to Dockerized Django at `API_ORIGIN`. Login,
logout, JWT refresh, pages, filters and file uploads should be tested here.
**Do not containerize the frontend** for this architecture.

The live Netlify deployment instead needs the real backend HTTPS origin in its
**server-side** `API_ORIGIN` environment variable and matching proxy secret.
Use the actual new SheriaLab domain in its deployment settings once finalized;
`CORS_EXTRA_ORIGINS` / `CSRF_EXTRA_TRUSTED_ORIGINS` are supported on Django.
The frontend build should not expose private API or session secrets as
`VITE_*` variables.

## Step 7: Benchmarks and acceptance checks

Warm the endpoints before recording comparisons. Example:

```bash
python3 docker/bench_http.py 'http://127.0.0.1:8000/api/chatbot/stats/' --requests 100 --concurrency 4
python3 docker/bench_http.py 'http://127.0.0.1:8000/api/marketplace/search/?type=all' --requests 100 --concurrency 4
python3 docker/bench_http.py 'http://127.0.0.1:8000/api/chatbot/search/cases/?page_size=20' --requests 100 --concurrency 4
curl -sS -o /dev/null -w 'TTFB %{time_starttransfer}s total %{time_total}s\n' http://127.0.0.1:3000/
```

Run Chrome DevTools Network/Performance or Lighthouse on home, search,
marketplace, login, chat and a case detail page. Record baseline and post-change
p50/p95 latency, TTFB, LCP, INP, CLS, HTTP status and request counts under the
**same dataset, test hardware, concurrency and network conditions**. Reasonable
initial investigation targets (not performance guarantees) are LCP ≤2.5s,
INP ≤200ms and CLS ≤0.1 for the 75th-percentile experience; set actual API
p95 objectives from observed baseline and application requirements. Chat's
time-to-first-answer/token should be tracked separately from total completion,
including external Groq and embedding initialization latency.

## Recovery and shutdown

```bash
docker compose --env-file .env.docker logs -f api
docker compose --env-file .env.docker restart api
docker compose --env-file .env.docker down
# DO NOT run `down -v` unless you intentionally want to erase the local data/index.
```

Data and the model index survive container recreation in named volumes.
Local named volumes alone are **not backups**. Production should use managed
PostgreSQL, an appropriately secured shared Redis service and an intentional
vector-index persistence plan; scaling multiple replicas over a local Chroma
SQLite directory is **not** safe by default. Keep `LOCAL_HTTP=false` in public
HTTPS deployments. Configure TLS, backups, monitoring, object storage, resource
requests/limits and secrets management before pushing to Kubernetes.
