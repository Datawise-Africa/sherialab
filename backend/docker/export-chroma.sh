#!/usr/bin/env bash
# Export the Docker-managed Chroma volume as a portable artifact.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f .env.docker ]]; then
  echo 'Missing .env.docker. Run ./docker/setup-local.sh first.' >&2
  exit 2
fi
OUT="${1:-./chroma-export.tar.gz}"
if [[ -e "$OUT" || -e "$OUT.sha256" ]]; then
  echo "Refusing to overwrite $OUT or its checksum. Choose a fresh path." >&2
  exit 2
fi
if [[ -n "$(docker compose --env-file .env.docker ps --status running -q api worker)" ]]; then
  echo 'Stop API and worker first for a consistent Chroma snapshot:' >&2
  echo '  docker compose --env-file .env.docker stop api worker' >&2
  exit 2
fi
mkdir -p "$(dirname "$OUT")"
TEMP="$OUT.partial"
trap 'rm -f "$TEMP"' EXIT
docker compose --profile corpus --env-file .env.docker run \
  --rm --no-deps -T embed sh -c \
  'test -s /srv/app/chroma_db/chroma.sqlite3 || { echo "Chroma index is empty; build embeddings first" >&2; exit 2; }; exec tar -czf - -C /srv/app/chroma_db .' \
  > "$TEMP"
gzip -t "$TEMP"
mv "$TEMP" "$OUT"
(
  cd "$(dirname "$OUT")"
  sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256"
)
echo "Exported $OUT and $OUT.sha256"
echo 'These artifacts may contain excerpts from the legal corpus; transfer/store securely.'
