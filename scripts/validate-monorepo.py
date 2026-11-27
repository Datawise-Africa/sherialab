#!/usr/bin/env python3
"""No-network, non-secret architectural contract checks for SheriaLab."""
from pathlib import Path
import json
import re

root = Path(__file__).resolve().parent.parent
required = [
    'backend/Dockerfile', 'backend/manage.py', 'backend/config/settings/production.py',
    'backend/docker/entrypoint.sh', 'backend/compose.yaml', 'frontend/package.json',
    'frontend/pnpm-lock.yaml', 'frontend/react-router.config.ts',
    'frontend/netlify.toml', 'frontend/app/lib/auth/session.server.ts',
    '.github/workflows/backend-image.yml', '.github/workflows/frontend-production.yml',
    '.github/workflows/backend-production.yml', 'compose.yaml',
]
for path in required:
    assert (root / path).is_file(), f'missing {path}'

frontend = json.loads((root / 'frontend/package.json').read_text())
assert frontend['private'] is True
assert 'react-router build' in frontend['scripts']['build']
assert 'netlifyReactRouter' in (root / 'frontend/vite.config.ts').read_text()
assert 'ssr: true' in (root / 'frontend/react-router.config.ts').read_text()
assert 'SESSION_SECRET' in (root / 'frontend/app/lib/auth/session.server.ts').read_text()
image = (root / '.github/workflows/backend-image.yml').read_text()
assert 'sheria-ai-backend' in image and 'target: runtime' in image
assert 'context: ./backend' in image
assert 'FROM python:3.11' in (root / 'backend/Dockerfile').read_text()
assert 'USER app' in (root / 'backend/Dockerfile').read_text()
assert 'datawise-gpt-docker' in (root / 'compose.yaml').read_text()
assert 'backend/compose.yaml' in (root / 'compose.yaml').read_text()
assert 'backend/.env.docker' in (root / 'compose.yaml').read_text()
assert 'frontend' in (root / '.github/dependabot.yml').read_text()
assert 'backend' in (root / '.github/dependabot.yml').read_text()
assert not any((root / sub / '.git').exists() for sub in ('backend','frontend'))
assert not any((root / sub / '.env').exists() for sub in ('backend','frontend'))
assert 'skip_staging_check=true' in (root / '.github/workflows/backend-production.yml').read_text()
assert 'on:\n  workflow_dispatch:' in (root / '.github/workflows/backend-production.yml').read_text()
assert 'on:\n  workflow_dispatch:' in (root / '.github/workflows/frontend-production.yml').read_text()
print('SheriaLab monorepo structural/CI contract checks passed')
