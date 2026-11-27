# Sheria Africa — optimization change manifest

The two source trees are the supplied backend/frontend snapshots with the
specific changes below. No original `.env`, `.git`, virtualenv, build output or
log files are packaged. Compare with existing repositories before merging;
this is not a claim of a passing deployment.

## Backend changes

| File | Action | Reason |
| --- | --- | --- |
| `config/settings/base.py` | Updated | Persistent healthy PostgreSQL connections, optional shared Redis caching, origin config extension, request timing middleware |
| `config/settings/production.py` | Updated | Optional structured-duration-aware console logging for containers; existing file logging retained outside containers |
| `config/settings/container.py` | New | Production settings with explicit local HTTP/cookie override; disabled public HTTPS deployments |
| `config/health.py`, `config/urls.py` | New / updated | Liveness and dependency readiness endpoint; minimal JSON results |
| `config/timing.py` | New | `Server-Timing` Django request latency for API inspection |
| `apps/chatbot/views.py` | Updated | Batched saved-case flags, avoid duplicate case count, optional facet skipping, SQL year aggregate + 60s cached public stats, batched conversation message count |
| `apps/chatbot/serializers.py` | Updated | Respect prefetched saved IDs and annotated message counts instead of per-row queries |
| `apps/chatbot/agents/runtime.py` | Updated | Thread-safe singleton initialization, preventing concurrent cold-start embedding model loads |
| `apps/marketplace/views/public.py` | Updated | Keep individual directory QuerySets lazy so database pagination runs before rows/prefetches are materialized |
| `apps/marketplace/search.py` | Updated | Mixed directory returns page-bounded lazy merged results with DB counts; prefetch firm roster/member practice areas |
| `apps/marketplace/models/firm.py` | Updated | Reuse already-prefetched offices for primary office lookup |
| `apps/marketplace/serializers/public.py` | Updated | Reuse prefetched practice areas and active lawyer memberships for firm listing cards |
| `Dockerfile`, `compose.yaml`, `.dockerignore` | New | CPU-only backend image and Compose for local API/Postgres/Redis/worker/test |
| `requirements.docker.txt` | New | Runtime-only version-ranged dependencies with missing Celery/Redis and no CUDA extras |
| `docker/entrypoint.sh`, `docker/setup-local.sh` | New | Startup roles, safe local secret generation |
| `.env.docker.example`, `.gitignore` | New / updated | Template and exclusion of generated local secrets |
| `tests/test_performance_hotpaths.py` | New | Query and response contract regression tests |
| `docker/bench_http.py` | New | Localhost-only concurrent HTTP latency/p95 benchmark |
| `README_LOCAL_DOCKER.md` | New | Complete local startup, test, benchmark and known data dependency guide |

## Frontend changes (Netlify deployment remains unchanged)

| File | Action | Reason |
| --- | --- | --- |
| `app/routes/home/index.tsx` | Updated | Replaces four SSR Django calls (three case searches) with two concurrent calls, reuses newest preview rows and facets, aborts slow decorative data after four seconds |
| `app/routes/bff.$.ts` | Updated | Forwards upload bodies as streams rather than eagerly buffering bytes; passes Django `Server-Timing` to browser |
| `vite.config.ts` | Updated | Prevents development instrumentation plugin from running in Netlify builds |

## Deliberately unchanged

- Identity/session scheme and httpOnly-cookie BFF boundary (security-sensitive).
- Public search URL and response structure; `include_facets=0` is opt-in.
- Legal retrieval relevance thresholds, prompts, law citations, source hierarchy
  and model selection (need evaluation dataset before altering retrieval quality).
- Database migrations/schema; no destructive data changes.
- Netlify frontend hosting. Its existing Dockerfile is not used.
- User-uploaded secrets; they are excluded, not propagated or recycled.

## Validation status

- Completed: Python `compileall`, shell syntax checks, Compose YAML parse, static
  inspection, and source-level contract reviews.
- Not completed in this execution environment: Docker image build, Django
  migrations/test suite, frontend `pnpm install`/build/tests, live browser checks,
  database profiling, representative RAG benchmark, and real p95/TTFB/Lighthouse
  measurement. The environment has no Docker engine, PostgreSQL service,
  installed project dependencies or mounted production dataset/index.
- Run `README_LOCAL_DOCKER.md` in the intended Ubuntu/Docker environment and
  treat failures as blockers before production migration.

## Addendum — Docker legal-corpus jobs and off-server Chroma workflow (2026-11-17)

| File | Action | Why |
| --- | --- | --- |
| `compose.yaml` | Updated | Adds opt-in `corpus` profile with read-only-host-data `ingest` and CPU/memory-capped `embed` one-off services; normal API boot remains free of ingestion and embedding |
| `data/README.md` | Added | Explains where approved source Excel/PDF files belong; source data is excluded from image and Git |
| `.dockerignore`, `.gitignore` | Updated | Prevents corpus data, processed files, Chroma archives and PostgreSQL dumps from entering the Docker build or source control |
| `.env.docker.example` | Updated | Documents resource caps for the local embedding job |
| `requirements.docker.txt` | Updated | Adds openpyxl/xlrd: pandas Excel ingestion needs these engines for .xlsx/.xls |
| `apps/chatbot/management/commands/ingest_cases.py` | Updated | Optional `--strict-errors` returns a failed exit code on absent input or ingestion errors; default non-Docker behavior preserved |
| `apps/chatbot/management/commands/build_embeddings.py` | Updated | Preflight corpus counts before model load/rebuild; bounded embedding batches, streamed Constitution and legislation chunks, optional strict exit code, parameter validation |
| `apps/chatbot/management/commands/verify_vector_index.py` | Added | Scans existing Chroma metadata for dangling/mismatched PostgreSQL case, constitution and legislation references after local build or index transfer |
| `docker/export-chroma.sh` | Added | Copies entire named Chroma volume into gzip archive with SHA-256; requires API/worker stopped; does not mutate database |
| `docker/import-chroma.sh` | Added | Checks archive safety/checksum and loads only into an empty named volume, preventing unsafe live-index merges |
| `README_CORPUS_DOCKER.md`, `README_LOCAL_DOCKER.md`, `README.md` | Added/updated | Step-by-step initial corpus, two off-server deployment paths, safety and compatibility requirements |
| `tests/test_corpus_docker_jobs.py` | Added | Regression tests for strict ingestion and safe empty-corpus rebuild/dry-run behavior |

**Not automatically included in the ZIP:** legal source files, a populated
PostgreSQL database, Chroma index files, Groq credentials or production secrets.
Docker build and live Django integration tests still require a Docker-enabled
machine with the application services running; static checks alone are not
production acceptance.
