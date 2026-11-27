#!/usr/bin/env bash
# Load a vetted Chroma archive into an EMPTY Docker-managed Chroma volume.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
if [[ $# -ne 1 || ! -f "$1" ]]; then
  echo 'Usage: ./docker/import-chroma.sh /path/to/chroma-export.tar.gz' >&2
  exit 2
fi
ARCHIVE="$(realpath "$1")"
if [[ ! -f .env.docker ]]; then
  echo 'Missing .env.docker. Run ./docker/setup-local.sh first.' >&2
  exit 2
fi
if [[ -n "$(docker compose --env-file .env.docker ps --status running -q api worker)" ]]; then
  echo 'Stop API and worker before importing Chroma; index files must not be in use.' >&2
  exit 2
fi
if [[ -f "$ARCHIVE.sha256" ]]; then
  (cd "$(dirname "$ARCHIVE")" && sha256sum -c "$(basename "$ARCHIVE").sha256")
else
  echo 'Warning: no sidecar .sha256 found; verify the archive origin independently.' >&2
fi
# Do not extract untrusted tar entries (absolute paths, parent traversal, symlinks).
python3 - "$ARCHIVE" <<'PY'
import sys, tarfile
from pathlib import PurePosixPath
archive = sys.argv[1]
with tarfile.open(archive, 'r:gz') as tar:
    names = set()
    for member in tar:
        path = PurePosixPath(member.name)
        if path.is_absolute() or '..' in path.parts or not (member.isfile() or member.isdir()):
            raise SystemExit(f'Unsafe archive member: {member.name!r}')
        names.add(str(path).lstrip('./'))
    if 'chroma.sqlite3' not in names:
        raise SystemExit('Not a Chroma export: chroma.sqlite3 is missing.')
print('Chroma archive structure verified.')
PY
# Deliberately refuses to overwrite an existing index. Use a fresh volume for
# replacement; a half-merged SQLite/HNSW directory can corrupt retrieval.
docker compose --profile corpus --env-file .env.docker run \
  --rm --no-deps -T embed sh -c \
  'if [ -n "$(find /srv/app/chroma_db -mindepth 1 -maxdepth 1 -print -quit)" ]; then echo "Chroma volume is not empty. Aborting; import into a fresh volume." >&2; exit 3; fi; exec tar -xz -C /srv/app/chroma_db --no-same-owner' \
  < "$ARCHIVE"
echo 'Chroma archive imported. Run verify_vector_index against the matching PostgreSQL corpus before starting API.'
