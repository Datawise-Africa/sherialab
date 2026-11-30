#!/usr/bin/env python3
"""Offline structural contract for a centrally-published SheriaLab image."""
from pathlib import Path
import json

root = Path(__file__).resolve().parent.parent
required = [
    'backend/Dockerfile', 'backend/manage.py', 'backend/config/settings/production.py',
    'backend/docker/entrypoint.sh', 'backend/compose.yaml', 'frontend/package.json',
    'frontend/pnpm-lock.yaml', 'frontend/react-router.config.ts',
    'frontend/netlify.toml', 'frontend/app/lib/auth/session.server.ts',
    '.github/workflows/ci.yml', 'docs/CENTRAL_PUBLISHING.md', 'compose.yaml',
]
for path in required:
    assert (root / path).is_file(), f'missing {path}'

frontend = json.loads((root / 'frontend/package.json').read_text())
assert frontend['private'] is True
assert 'react-router build' in frontend['scripts']['build']
assert 'netlifyReactRouter' in (root / 'frontend/vite.config.ts').read_text()
assert 'ssr: true' in (root / 'frontend/react-router.config.ts').read_text()
assert 'SESSION_SECRET' in (root / 'frontend/app/lib/auth/session.server.ts').read_text()
assert 'FROM python:3.11' in (root / 'backend/Dockerfile').read_text()
assert 'USER app' in (root / 'backend/Dockerfile').read_text()
assert 'datawise-gpt-docker' in (root / 'compose.yaml').read_text()
assert 'backend/compose.yaml' in (root / 'compose.yaml').read_text()
assert 'backend/.env.docker' in (root / 'compose.yaml').read_text()
assert 'frontend' in (root / '.github/dependabot.yml').read_text()
assert 'backend' in (root / '.github/dependabot.yml').read_text()
assert not any((root / sub / '.git').exists() for sub in ('backend','frontend'))
assert not any((root / sub / '.env').exists() for sub in ('backend','frontend'))
ci = (root / '.github/workflows/ci.yml').read_text()
assert 'needs: [backend, frontend]' in ci
assert 'test "$BACKEND_RESULT" = success' in ci
assert 'test "$FRONTEND_RESULT" = success' in ci
assert 'pnpm test:run' in ci and '--profile test run --rm -T tests' in ci
for obsolete in ('backend-image.yml', 'backend-production.yml', 'frontend-production.yml'):
    assert not (root / '.github/workflows' / obsolete).exists(), f'unsafe stale workflow {obsolete}'
print('SheriaLab monorepo central-publication and CI contract checks passed')
