# Ingestion errors and performance — Docker workflow

This repository contains two separate remedies: host-file permissions, and an
**opt-in** database batching option. The first is required; the second should be
benchmarked against a disposable PostgreSQL corpus before production use.

## Why eight PDFs returned `[Errno 13] Permission denied`

`ingest` runs inside Docker as UID 10001 and sees `./data` as a **read-only**
bind mount. Read-only does not grant read permission to host files, nor does it
make a mode-0600 file readable by an unrelated container user.

From the **host** project root:

```bash
ls -ld data
ls -l data/*.pdf
namei -l 'data/Penal Code_20260903_124032.pdf'
```

For non-confidential corpus files only, grant read access to the affected PDFs:

```bash
sudo chmod o+r 'data/Penal Code_20260903_124032.pdf'
# Repeat for each of the eight affected files.
```

Prefer a dedicated group or a private staging directory if the legal sources
are sensitive. Do not use `chmod -R 777` and do not run the API as root.

Once rebuilt, check file readability **before** any new writes:

```bash
docker compose --env-file .env.docker build api
docker compose --profile corpus --env-file .env.docker run --rm ingest \
    python manage.py ingest_cases --preflight --strict-errors
```

The preflight scans all eligible input files under `data/` and fails immediately
if the container cannot open any of them. It makes **no database writes**.

## Resume only the eight failed PDFs

The previous run already ingested all cases and the ten PDFs that it could read.
There is **no reason to re-import both 6,521-row Excel files** just to retry
the eight failures. After fixing permissions, process individually:

```bash
docker compose --profile corpus --env-file .env.docker run --rm ingest \
    python manage.py ingest_cases --file 'data/Penal Code_20260903_124032.pdf' \
    --skip-processed --strict-errors
```

Repeat with the other seven filenames. **Before** retrying, compare versions,
source dates, SHA256 checksums and source registration: filenames differing by
timestamp may represent different official versions, not redundant copies.
Never skip a legitimate distinct legal expression merely to improve speed.

## Why the prior run was slow

- Both Excel files had 6,521 rows; the importer processed 13,042 rows.
- The legacy code used a `SELECT` and a separate `INSERT`/`UPDATE` inside a
  per-case transaction for each row.
- Multiple PDF copies caused repeated upserts. The reported 3,698 legal-
  provision operations include imports and updates; they are not 3,698 unique
  provisions.
- PDF text was extracted once to identify the document and then again to
  parse it. The new command reuses the first extraction.

The new command reports elapsed seconds for each file, so you can distinguish
Excel/ORM cost from parsing or SQL update cost.

## Opt-in faster case-law ingestion (for a future run)

Do **not** use this simply to re-import the already successful case rows.
For new approved datasets, first test on a disposable copy of PostgreSQL:

```bash
docker compose --profile corpus --env-file .env.docker run --rm ingest \
    python manage.py ingest_cases --file 'data/new_cases.xlsx' \
    --skip-processed --strict-errors --bulk-cases --case-batch-size 100
```

The bulk option:
- Looks up matching `(case_name, decision_date)` rows once per 100 input rows.
- Uses `bulk_create`/`bulk_update` instead of per-row SQL calls.
- Preserves the PostgreSQL `Case.id` for matched existing cases.
- Avoids updating genuinely unchanged rows.
- Retains the old behavior for rows missing a case name or decision date.
- Applies the Case model's domain/citation normalization explicitly, as bulk
  writes do not invoke `Case.save()`.

The batches are atomic; if a batch encounters a SQL error, none of that batch's
writes persist. The strict command then fails. No database schema changes are
required. The returned counts represent rows matched/inserted, whereas the
number of actual DB UPDATE statements can be smaller due to unchanged rows.

**Limitations:** SQL batching can change how mid-batch write failures are
reported; it must be tested against a copy of your corpus and PostgreSQL
triggers before production rollout. Benchmarks and Django DB tests have not
been run in the artifact environment.

## After successful ingest

Check `legal_corpus_status` and corpus versions before rebuilding Chroma. A
PostgreSQL data update may leave previously generated Chroma documents stale.
Build and verify embeddings on your **local** machine as previously described,
then transfer a matching PostgreSQL/Chroma pair to production.
