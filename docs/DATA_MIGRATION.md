# SheriaLab source data migration — production-only

**No live migration has been executed.** These are the steps for an authorized
operator after code/image review, backup restoration drills and source inventory.
The old backend must stay operational until the cutover decision.

## 1. Inventory the source environment (read only)

From the existing standalone Docker backend, record:

- Compose project name and current container health; PostgreSQL major version,
  database name and role (avoid printing actual passwords).
- Django migration status (`python manage.py showmigrations`), extensions and
  schema state; critical row counts by table.
- Chroma directory location and `chroma.sqlite3`, collection names, counts,
  embedding model ID and approximate size.
- `media/` and `private_media/` file counts, directory permissions and size.
- S3 bucket contents, prefix/access policies, encryption keys, and references
  in PostgreSQL. Chat documents may already live in S3.
- Existing `SECRET_KEY`, `FIELD_ENCRYPTION_KEY` and frontend shared proxy secret
  from secure team storage, not from logs or Git.

**Important:** a source copy taken while the application is writing can be
inconsistent with its Chroma index and media. For the final transfer, pause
new source writes and active ingestion/embedding jobs as well as web writes.

## 2. Backups and checksums

From old backend root (the original stack), after confirming service names and
source DB environment:

```bash
mkdir -p "$HOME/secure-backups/sheria"
chmod 700 "$HOME/secure-backups/sheria"
OUT="$HOME/secure-backups/sheria/sheria-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker compose --env-file .env.docker exec -T db sh -c \
  'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner --no-acl' > "$OUT"
pg_restore --list "$OUT" >/dev/null
sha256sum "$OUT" > "$OUT.sha256"
```

`pg_dump -Fc` captures a consistent relational database snapshot, but **not**
Chroma or filesystem blobs. Export those with the supplied
`backend/docker/export-chroma.sh` (only after stopping API and workers for the
consistent export). Validate all checksums and archive members. Check archives
for dangerous paths before extraction, and treat them as confidential data.
Record protected object identities and a snapshot timestamp. Do not commit any
backup or `.env` file.

## 3. Restore into a clean target

The production shared PostgreSQL Pod has a dedicated empty database `sheria`
and role `sheria`. Verify first that there are no application tables and that
an approved backup/restore procedure exists for the target shared server.

For a rehearsed **clean database only**, with source and target schema versions
confirmed compatible, the general import shape is:

```bash
kubectl exec -i -n production postgres-0 -- \
  pg_restore -U postgres -d sheria --no-owner --no-acl \
  --role=sheria --exit-on-error < /path/to/verified.dump
```

This writes real data: run it **only** during the approved data migration; never
against an already-populated database and never without a validated recovery
point. Check PG extensions and ownership and compare representative table and
row counts. A PostgreSQL dump/restore does not recreate application passwords
or restore Chroma/media.

Do not run Django migrations until after the source data is restored into the
correct database and the release's migration plan is reviewed. The existing
GitOps Helm hook runs `python manage.py migrate --noinput` before the first app
rollout; ensure schema compatibility and a rollback strategy.

## 4. Chroma and media

The chart mounts `data-sheria-ai-backend-0` (single RWO PVC):

- `/srv/app/chroma_db` (subPath `chroma_db`)
- `/srv/app/media` (subPath `media`)
- `/srv/app/private_media` (subPath `private_media`)
- `/home/app/.cache/huggingface` (subPath `huggingface`)

First deploy a *safe data-seeding job or helper Pod* with the same PVC mounted,
without running the web API concurrently, and transfer verified Chroma/media
archives into exact target subpaths. The target directories must be writable by
UID/GID 10001. Verify `chroma.sqlite3`, counts and file ownership after import.
Only **one writer** should manipulate this local Chroma store. Do not rebuild
embeddings in production just to circumvent a failed import; the model can
consume significant RAM, and the index may need a consistent snapshot.

The current Celery tasks (`apps/marketplace/tasks.py`) send notification emails
and query PostgreSQL; they do not access Chroma/media, so a worker PVC mount is
**not currently required**. Reassess if new background file/vector tasks ship.

## 5. Validation, freeze and cutover

1. Test new API on a protected prelaunch path, preserving the old source.
2. Verify signatures/encrypted DB fields with the **existing** keys, Chroma
   collection and document counts, private media downloads and S3 access.
3. Stop source writes, background ingestion and uploads; export final coherent
   DB/Chroma/media snapshot and record the recovery point.
4. Import/verify the final snapshot, run app migrations, test search/chat/auth,
   and explicitly approve production backend activation.
5. Update the Netlify site to point its server API origin to
   `https://api.sherialab.com`; smoke test sessions and BFF routes.
6. Keep old environment as rollback source until a formal observation and
   reconciliation window ends. Resume writes only on one active environment.

**Data deletion, production rewrites and DNS cutover are outside the scope of
this source monorepo generation.**
