# Sheria Africa — code-based performance and deployment audit

**Sources inspected:** `datawise_gpt(5).zip` (Django/DRF) and
`sheria-ai-ui(3).zip` (React Router 7, Netlify). Audit uses code inspection;
no timings are asserted from a live system. Backend/Frontend optimized snapshots
are attached separately.

## Architecture and observed risks

### 1. Landing page: render-blocking backend dependencies

`frontend/app/routes/home/index.tsx` previously performed four parallel
server-side calls: stats, a randomized case-search page, newest cases and a
third case-search for facets. Although parallel, the SSR loader must await the
slowest. Each case-search runs pagination, aggregates facets and may sort
large SQL result sets. The new loader issues only two calls: stats and 12
newest cases, reuses the latter's facets/total and first four recent cases,
and caps optional server rendering data wait at 4s. The rotating preview is
now drawn from 12 recent cases, rather than a SQL-randomized pool. Confirm the
changed hero selection experience is acceptable to the product team.

**Measurement:** compare home TTFB and backend request trace (four calls
before vs two after), then Lighthouse LCP and CLS under simulated mobile
connection.

### 2. Case-search query multiplicity and serialization

`backend/apps/chatbot/views.py` used both `queryset.count()` and a Django
`Paginator` with its own count. `CaseSerializer.get_saved` checked the saved
status with `SavedCase.objects.filter(...).exists()` **for each displayed
case** for signed-in users. At page size 50, that can mean 50 separate
point queries. The optimized version uses the paginator's cached count and one
saved-case lookup for the current page, with serializer context as a set.
The endpoint can now skip facets explicitly with `include_facets=0` for clients
that do not show facet filters. The default returns the same response keys.

**Measurement:** Django query capture/count and PostgreSQL `EXPLAIN (ANALYZE,
BUFFERS)` on representative filtered queries; p95 per keyword and corpus size.
Avoid running `EXPLAIN ANALYZE` on sensitive production workloads casually.

### 3. Platform stats SQL and cache storage

The public `/api/chatbot/stats/` endpoint loaded all non-null years into
Python before taking min/max; the optimization computes `Min/Max` in
PostgreSQL and caches this *public aggregate only* for 60s. The original
`DatabaseCache` inserted additional PostgreSQL operations into application
counters and facet caching. In the container `CACHE_URL` selects Django's
shared Redis backend so quotas stay shared across Gunicorn workers. Test settings
continue using isolated `LocMemCache`.

**Trade-off:** public counts may lag data changes for up to one minute.
**Measurement:** compare stats query counts, p50 and p95 warm/cold paths.

### 4. Marketplace directory: page boundedness and N+1 relations

`backend/apps/marketplace/views/public.py` materialized full matching QuerySets
for `type=lawyers` / `type=firms`, and the combined search in
`backend/apps/marketplace/search.py` materialized all matching lawyers and
firms with `list()` before Python sorting and **then** pagination. The
individual directories now paginate lazy QuerySets directly. For
combined results, it now obtains two SQL counts and fetches at most the
page-window top-N per type, merges and slices. This limits row materialization
when the matching directory grows. Individual `FirmProfile.primary_office`
reads used `.filter(...).first()` even when `offices` were prefetched. Firm
practice areas were assembled using a query for each firm result. The
optimized serializer consumes prefetched roster and active-member practice
areas (the source of truth is unchanged).

**Known product limitation, inherited:** combined `sort=reviews` / `experience`
still uses the historical rating-based mixed ranking. Correct unified
cross-entity ranking requires a separately specified sort contract; changing
this without product acceptance would be a behavioral change. Large deep
pagination may still become expensive, though bounded per page; a denormalized
listing/index may be warranted once volume justifies it.

**Measurement:** `CaptureQueriesContext` by page size (20/50) and total
matching profiles (100/1k/10k); assess DB CPU, p95, memory, result ordering.

### 5. Conversation list

`ConversationListSerializer.message_count` counted messages for each
conversation. The list now annotates counts in one grouped SQL query.

### 6. Chat RAG and concurrency

`apps/chatbot/agents/runtime.py` lazily creates a `SentenceTransformer`, Chroma
client/collections and multiple Groq chat handles. Lazy initialization avoids
startup latency, but unguarded simultaneous cold requests can instantiate
multiple copies. A lock now serializes first initialization per process.
Cold model download/loading, embeddings, vector search, triage/research and
external Groq latency remain distinct parts to instrument. The existing
SSE keepalive and maximum turn timeout were **not** changed because the
streaming and relevance tests should guard this behavior. Gunicorn `gthread`
serves SSE but each active stream holds a thread; monitor concurrency and
memory instead of blindly increasing worker count.

**Measurement:** cold start vs warm start, embedding generation, Chroma query,
Postgres case/provision fetch, each Groq call, SSE first token, total duration,
error/timeout rate; run the existing chatbot quality/evaluation datasets.

### 7. SSR BFF and uploads

`frontend/app/routes/bff.$.ts` previously read entire request bodies with
`await request.arrayBuffer()`. It now forwards the Request stream to Django
with Node fetch's `duplex: 'half'`. This avoids deliberate whole-request
buffering in application code and improves upload memory behavior, although
Netlify's platform may still buffer requests or impose upload limits. The
proxy continues to set Authorization server-side, honor httpOnly sessions,
forward only selected identity headers and preserve SSE response streaming.
Django's `Server-Timing` header is passed through for diagnostics.

**Measurement:** browser upload test for text/PDF/DOCX, binary integrity,
large-file memory profile, first SSE event/TTFB, auth and error responses.

### 8. Frontend rendering, caching and bundles

The frontend uses route-based modules, TanStack Query with a five-minute
default `staleTime`, and debounced search entry (`250ms`), all worth preserving.
Its large feature surface includes admin, marketplace, legal research, case
preview and chatbot; actual route bundle sizes must be obtained from a clean
`pnpm build` (the packaged `dist/` in the original upload was not a reliable
current production build). Devtools instrumentation is disabled in the Netlify
build. Review expensive React renders with React Profiler before adding
`memo`/`useMemo` indiscriminately. Security boundary: do not bypass `/bff/*`
for authenticated requests without a proper auth redesign.

**Measurement:** Lighthouse per route, React Profiler, downloaded and parsed
JS size, HTTP waterfall and query-fetch counts; inspect real Netlify function
execution times and Django upstream timings together.

### 9. Dockerization and infrastructure readiness

Original `requirements.txt` is an unpinned broad environment snapshot and
includes `nvidia-*` GPU dependencies despite CPU-only deployment needs. It
also lacks Celery even though `apps/marketplace/tasks.py` imports it. A
separate version-bounded runtime dependency file and CPU-only PyTorch install
are supplied, along with one-role-per-container Compose services, PostgreSQL
and Redis named volumes, a one-shot migration/static step, health checks and
non-root Gunicorn execution. The CPU model is shared by threads in the one
Gunicorn process, reducing duplicate memory versus several model-loading
workers. `DB_CONN_MAX_AGE` controls database connection persistence.

**Important:** the separate runtime dependency resolution is not verified by a
Docker build here. Complete the container install/test run before relying on
it. Record resulting exact dependency versions (`pip freeze`) and produce a
locked build for repeatable production releases once validated.

## Security and correctness caveats

- `.env` files in source archives were not copied into the delivery bundles;
  rotate secrets if source archives containing them were shared outside a
  trusted channel. Never put production secrets into image layers.
- The BFF per-client-IP trust secret must match frontend and backend. The
  frontend session signing secret is separate from Django `SECRET_KEY`.
- Redis is a shared quota/cache store, not an authorization system. Backups of
  sensitive legal documents belong in private object storage, not the public
  `/media/` location.
- New frontend/backends domains are configured via `ALLOWED_HOSTS`,
  `API_ORIGIN`, `FRONTEND_URL`, `CORS_EXTRA_ORIGINS` and
  `CSRF_EXTRA_TRUSTED_ORIGINS`; actual domains must be confirmed first.
- DOCR is an image registry, not a shared data store. A Chroma local directory
  mounted inside a container is not a horizontally scalable cluster vector DB.
- SQLite is intentionally **not** introduced. Tests and app use PostgreSQL.

## Release gate

1. Docker image resolves dependencies and `docker compose up` reaches healthy
   status under local production-like settings (without DEBUG).
2. Full backend PostgreSQL suite and frontend `pnpm test:run`, `pnpm typecheck`,
   `pnpm build` pass. Fix regressions without suppressing failing tests.
3. Source-backed research, chat and marketplace acceptance tests pass with a
   matched approved Postgres + Chroma dataset and a valid Groq key.
4. Log and compare p50/p95 per endpoint, initial home TTFB/LCP, chat first-token
   latency, upload behavior and concurrency under the same dataset/hardware.
5. Confirm privacy, email console isolation, JWT refresh, CORS, session cookies,
   file upload limits, backed-up persistent storage, monitoring and rollback.
6. Only then build/tag/push a **tested** immutable backend image to the shared
   DigitalOcean Container Registry for the phased infrastructure migration.
