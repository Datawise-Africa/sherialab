"""Offline checks that keep GitOps image and monorepo release assumptions explicit."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SheriaLabContractTests(unittest.TestCase):
    def read(self, p):
        return (ROOT / p).read_text()

    def test_source_components_exist(self):
        for p in ('backend/manage.py', 'backend/Dockerfile', 'frontend/app/root.tsx',
                  'frontend/react-router.config.ts', 'frontend/pnpm-lock.yaml'):
            with self.subTest(path=p):
                self.assertTrue((ROOT / p).is_file())

    def test_source_repositories_not_embedded(self):
        self.assertFalse((ROOT / 'frontend/.git').exists())
        self.assertFalse((ROOT / 'backend/.git').exists())

    def test_critical_private_data_not_embedded(self):
        for p in ('frontend/.env', 'backend/.env', 'backend/.env.docker',
                  'backend/chroma_db', 'backend/private_media'):
            with self.subTest(path=p):
                self.assertFalse((ROOT / p).exists())

    def test_runtime_image_contract(self):
        self.assertIn('USER app', self.read('backend/Dockerfile'))
        self.assertIn('target: runtime', self.read('.github/workflows/backend-image.yml'))
        self.assertIn('sheria-ai-backend', self.read('.github/workflows/backend-image.yml'))

    def test_django_liveness_routes(self):
        urls = self.read('backend/config/urls.py')
        self.assertIn('health/live/', urls)
        self.assertIn('health/ready/', urls)

    def test_react_router_ssr_not_static_only(self):
        self.assertIn('ssr: true', self.read('frontend/react-router.config.ts'))
        self.assertIn('netlifyReactRouter()', self.read('frontend/vite.config.ts'))
        deploy = self.read('.github/workflows/frontend-production.yml')
        self.assertIn('netlify deploy --build --prod', deploy)
        self.assertNotIn('--dir=build/client', deploy)

    def test_release_requires_explicit_approval(self):
        for p in ('.github/workflows/backend-production.yml',
                  '.github/workflows/frontend-production.yml'):
            release = self.read(p)
            self.assertIn('workflow_dispatch:', release)
            self.assertIn('environment: production', release)
        self.assertIn('skip_staging_check=true',
                      self.read('.github/workflows/backend-production.yml'))

    def test_compose_keeps_existing_volume_namespace(self):
        c = self.read('compose.yaml')
        self.assertIn('name: datawise-gpt-docker', c)
        self.assertIn('backend/compose.yaml', c)

    def test_platform_patch_uses_retain_storage_class(self):
        patch = self.read('deploy/patches/platform-gitops-sheria-retain.patch')
        self.assertIn('+  storageClass: do-block-storage-retain', patch)

    def test_frontend_repo_metadata_matches_new_remote(self):
        d = json.loads(self.read('frontend/package.json'))
        self.assertEqual(d['repository']['url'],
                         'https://github.com/Datawise-Africa/sherialab.git')


if __name__ == '__main__':
    unittest.main()
