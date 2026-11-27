#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ -e .env.docker ]; then
  echo '.env.docker already exists: not overwriting credentials.'
  exit 0
fi
python3 - <<'PY'
import base64, secrets
from pathlib import Path
p = Path('.env.docker.example').read_text()
replacements = {
    'SECRET_KEY=': 'SECRET_KEY=' + secrets.token_urlsafe(48),
    'FIELD_ENCRYPTION_KEY=': 'FIELD_ENCRYPTION_KEY=' + base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    'DB_PASSWORD=': 'DB_PASSWORD=' + secrets.token_urlsafe(24),
    'BFF_PROXY_SECRET=': 'BFF_PROXY_SECRET=' + secrets.token_urlsafe(48),
}
for old, new in replacements.items():
    p = p.replace('\n' + old + '\n', '\n' + new + '\n', 1)
Path('.env.docker').write_text(p)
Path('.env.docker').chmod(0o600)
PY
echo 'Created .env.docker with local-only generated secrets; add GROQ_API_KEY to test chat.'
