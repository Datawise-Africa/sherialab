"""Offline checks guarding the reviewed SheriaLab / central GitOps contract."""
import json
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
        self.assertIn('AS runtime', self.read('backend/Dockerfile'))
        self.assertIn('sheria-ai-backend', self.read('docs/CENTRAL_PUBLISHING.md'))

    def test_django_liveness_routes(self):
        urls = self.read('backend/config/urls.py')
        self.assertIn('health/live/', urls)
        self.assertIn('health/ready/', urls)

    def test_react_router_ssr_not_static_only(self):
        self.assertIn('ssr: true', self.read('frontend/react-router.config.ts'))
        self.assertIn('netlifyReactRouter()', self.read('frontend/vite.config.ts'))
        self.assertIn('Netlify', self.read('docs/CENTRAL_PUBLISHING.md'))

    def test_production_release_is_not_automated_from_source(self):
        for stale in ('backend-image.yml','backend-production.yml','frontend-production.yml'):
            self.assertFalse((ROOT/'.github/workflows'/stale).exists())
        self.assertIn('skip_staging_check=true', self.read('docs/CENTRAL_PUBLISHING.md'))

    def test_ci_requires_success_not_skips(self):
        ci=self.read('.github/workflows/ci.yml')
        self.assertNotIn('dorny/paths-filter', ci)
        self.assertIn('needs: [backend, frontend]', ci)
        self.assertIn('test "$BACKEND_RESULT" = success', ci)
        self.assertIn('test "$FRONTEND_RESULT" = success', ci)
        self.assertIn('pnpm build', ci)
        self.assertIn('--profile test run --rm -T tests', ci)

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
