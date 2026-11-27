# Sheria Africa — legal corpus setup and offline Chroma deployment

This guide applies to the **Docker backend** (`datawise_gpt_docker`). The
frontend stays on Netlify. It documents the application's existing two-stage
pipeline: `ingest_cases` populates PostgreSQL; `build_embeddings` reads those
PostgreSQL rows and writes persistent Chroma vector collections.

> **Critical invariant:** Chroma chunk metadata contains PostgreSQL primary
> keys (cases/Constitution: integer IDs; legal provisions: UUIDs). A Chroma
> index is usable only with the *matching* PostgreSQL corpus. Merely running
> `ingest_cases` against the same files on a different fresh database **does
> not guarantee identical IDs**. This is especially true for legislation,
> which generates UUIDs. Always validate the pairing after any transfer.

## Files, services and storage

- `data/` on the **host**: source `.xlsx`, `.xls`, and registered `.pdf` files.
  `ingest` mounts this directory at `/srv/app/data` **read-only** and runs
  `ingest_cases --skip-processed --strict-errors`. Files stay in place; no
  manual moving from `data/` to `processed/` is required.
- PostgreSQL: `sheria_postgres` Docker named volume. Stores authoritative
  case law, constitution and legal-provision rows, among other app data.
- Chroma: `sheria_chroma` Docker named volume at `/srv/app/chroma_db`. Stores
  the SQLite-backed vector index and its collection data, **not** inside an
  image. Runtime, embedding and validation jobs use the same mount.
- Model files: `sheria_hf_cache` volume. Downloaded on first embed/query;
  not included in the export archive. Production can download/warm the same
  `all-MiniLM-L6-v2` model when first needed.
- `ingest` and `embed` belong to the opt-in Compose profile `corpus`; normal
  `docker compose up -d` does **not** ingest data or generate embeddings.
- The `embed` job uses CPU PyTorch and small model batches, default 2 vCPUs,
  2 threads, and a 4 GiB container memory limit. Adjust in `.env.docker` as
  supported by the **building machine**, not the production server.

## First run: build the corpus locally

1. Extract the new backend repository and add your approved source files:

   ```text
   datawise_gpt_docker/
     data/
       Compiled Sheria Corpus.xlsx
       Constitution of Kenya.pdf
       ...other registered legislation PDFs...
     compose.yaml
     Dockerfile
     docker/
   ```

   Only PDF documents registered in `apps/chatbot/ingest/source_catalog.py`
   can be ingested as legal sources. Other PDFs are reported as errors. Do not
   commit or ship the source files in the Docker image.

2. Generate **local** environment credentials and build once:

   ```bash
   cd datawise_gpt_docker
   ./docker/setup-local.sh
   vim .env.docker
   docker compose --env-file .env.docker build
   docker compose --env-file .env.docker up -d db redis init
   docker compose --env-file .env.docker ps
   ```

   Wait for `init` to exit successfully after migrations and `collectstatic`.
   It is safe to rerun migrations; don't run ingestion before migrations.

3. Run ingest as a one-off container, checking its exit code:

   ```bash
   docker compose --profile corpus --env-file .env.docker run --rm ingest
   ```

   It processes all supported files in host `data/` and reports row import,
   update and error counts. `--strict-errors` makes missing files or failures
   nonzero exit code. To preview without writes:

   ```bash
   docker compose --profile corpus --env-file .env.docker run --rm ingest \
     python manage.py ingest_cases --dry-run --skip-processed --strict-errors
   ```

   It deliberately does not use `--wipe`, which deletes source-of-truth rows.
   If re-ingesting, review how existing case names/dates and legislation
   versions are upserted before proceeding.

4. Inspect PostgreSQL, then build Chroma on this **local** machine:

   ```bash
   docker compose --profile corpus --env-file .env.docker run --rm embed \
     python manage.py build_embeddings --dry-run

   # Initial build or deliberate full re-index. Never use --rebuild casually.
   docker compose --profile corpus --env-file .env.docker run --rm embed \
     python manage.py build_embeddings --rebuild --batch-size 16 \
       --encode-batch-size 16 --strict-errors
   ```

   `--rebuild` deletes the existing vector *collections* first, then regenerates
   them from PostgreSQL. It does not delete PostgreSQL rows, but it is
   destructive to the index: back up Chroma first if it is valuable. The
   command preflights source counts and fails before deletion when the
   PostgreSQL corpus is empty. Build with the API and Celery worker stopped
   to avoid concurrent SQLite/HNSW readers/writers during a rebuild.

5. Verify the PostgreSQL ↔ Chroma mapping **before** opening access:

   ```bash
   docker compose --profile corpus --env-file .env.docker run --rm embed \
     python manage.py legal_corpus_status
   docker compose --profile corpus --env-file .env.docker run --rm embed \
     python manage.py verify_vector_index
   docker compose --env-file .env.docker up -d api worker
   ```

   `verify_vector_index` scans Chroma chunk metadata against PostgreSQL IDs,
   case titles, Constitution article numbers and legislation instrument IDs.
   It returns nonzero on dangling or mismatched references. It also reports
   unindexed source rows, which need review. **This is not a full content hash
   audit**: keeping the original PostgreSQL backup paired with the Chroma
   artifact remains the strongest reproducibility guarantee.

## Export locally and copy to the server, without embedding there

On the local/build machine, after successful verification:

```bash
# Stop services that might access the SQLite-backed index while snapshotting.
docker compose --env-file .env.docker stop api worker
./docker/export-chroma.sh ./artifacts/chroma-2026-11-17.tar.gz
```

The script exports all files from the `sheria_chroma` named volume and writes
both a `.tar.gz` and a `.tar.gz.sha256` checksum. The exact name is your choice.
Store securely: vector indexes can contain case-text excerpts. Transfer both
files, for example with `scp` or `rsync`, over SSH. No embedding generation
or large model download is required on the server for this transfer step.

### Deployment strategy A — deploy a matched PostgreSQL + Chroma pair

Recommended for an **entirely new environment** when your *local* database is
also the authoritative seed corpus.

1. Take a consistent PostgreSQL backup of the validated local database and
   export its Chroma volume while application writers are stopped.
2. Restore PostgreSQL into a **new, empty destination database** using your
   standard database restore procedure; confirm migrations, primary keys and
   source counts. A full database dump may include user accounts or messages:
   only transfer an approved seed/development database, never real client
   records into an unauthorized environment.
3. On the server, initialize Docker configuration but leave API/worker stopped.
   Import Chroma to the **empty** `sheria_chroma` volume:

   ```bash
   ./docker/setup-local.sh   # LOCAL ONLY; for production use managed secrets
   ./docker/import-chroma.sh /secure/path/chroma-2026-11-17.tar.gz
   ```

   For production do **not** reuse the generated local `.env.docker` file;
   inject production secrets and use `LOCAL_HTTP=false` with TLS and proper
   host/origin settings. The Compose file is for local testing, not a complete
   internet-facing production manifest.
4. With destination PostgreSQL running and migrated, execute:

   ```bash
   docker compose --profile corpus --env-file .env.docker run --rm embed \
     python manage.py verify_vector_index
   ```

   The validation job loads no SentenceTransformer model and performs no
   embedding computation. Only start your app after it passes. For production
   restore the corpus using the correct deployment configuration, not by
   publishing the local loopback-only Compose file unchanged.

### Deployment strategy B — server already has authoritative PostgreSQL data

If the server already has the relevant cases/legislation, **do not simply
re-ingest the same files into a new local database and copy Chroma**. Instead:

1. Back up the authoritative server PostgreSQL corpus and restore it into an
   isolated local PostgreSQL database, preserving primary keys. Protect any
   personal/sensitive data and prefer a corpus-only or sanitized export.
2. Build embeddings **locally** against that restored database with the `embed`
   job. Make sure the embedding script/code, model, chunking policy and Chroma
   library version match the deployed image.
3. Stop local index readers/writers, export Chroma, and transfer the archive.
4. On the server, back up/retire the old index and import the new archive into
   a **fresh, empty** Chroma volume. Do not merge into a live existing volume.
   Deploy the *same tested Docker image digest* used to build the index, to avoid
   silent Chroma/PyTorch/model dependency drift between build and serving.
5. Run `verify_vector_index` against the live matching PostgreSQL source before
   starting API/worker.

This preserves the existing operational advantage of offline embedding, and
also preserves citations and legal-source lookups (which require matching IDs).

## Import safety and replacing an existing index

```bash
./docker/import-chroma.sh /secure/path/chroma-2026-11-17.tar.gz
```

The importer verifies a checksum if present, rejects unsafe archive paths and
**refuses to modify a nonempty Chroma volume**. Stop API/worker first. If
replacing a live index, create a separate empty index volume/staging location,
validate it against PostgreSQL, then perform an intentional maintenance-window
cutover/rollback. Do not use `docker compose down -v`: it would delete the
PostgreSQL volume as well. Never overwrite or copy files into a Chroma SQLite
index while the application is using it.

At Kubernetes stage, apply this same pattern with a dedicated offline
index-build job and a versioned PersistentVolumeClaim (or a separately operated
Chroma server). Avoid two independent replicas writing to the same local
Chroma PersistentClient directory. A multi-replica read path must be designed
and tested explicitly; don't assume a shared PVC makes SQLite safe.

## Performance and operational cautions

- Embedding **generation** is CPU/RAM intensive; runtime query embedding uses
  the same small model and still consumes RAM on production, even if the index
  is copied prebuilt. Measure API warm-start RSS and latency on the actual host.
- CPU-only PyTorch avoids unnecessary CUDA packages; reduce
  `EMBED_MAX_MEMORY`, `EMBED_CPUS` or `--encode-batch-size` if local hardware is
  constrained. A container limit prevents uncontrolled host-wide consumption
  but may cause the *embedding job* to be killed if its memory limit is too low.
- Data ingestion (especially PDF parsing) can itself be expensive; it runs in
  the `ingest` job rather than in API startup.
- Run any **rebuild** while API/worker are stopped; starting an old API process
  after an index swap risks cached Chroma handles pointing at stale files.
- The Chroma archive cannot stand in for a PostgreSQL backup. Keep both and
  record their deployment versions/hashes in your release notes.
- Each current document collection uses `all-MiniLM-L6-v2`; changing model
  architecture or chunk definitions requires a deliberate re-index, not just
  copying an incompatible vector store.
