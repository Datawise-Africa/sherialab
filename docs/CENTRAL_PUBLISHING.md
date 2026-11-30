# Central publishing and production release — SheriaLab

**Owner:** `Datawise-Africa/platform-gitops`.

This private app repository contains application code and **test-only CI**. It does **not** carry DigitalOcean credentials, Kubernetes kubeconfigs, a GitHub App private key, or a Netlify access token. There are deliberately **no registry-push or production-deploy workflows here**.

## How a backend commit becomes an image

1. Create a feature branch, open PR into `dev`, require **SheriaLab CI / Required checks** after verifying both `backend` and `frontend` actually ran and passed.
2. Promote vetted changes with a PR from `dev` into `main`. The `main` push runs both component tests again. A green status is insufficient unless `backend`, `frontend`, and `Required checks` are all `success`.
3. `platform-gitops` runs `.github/workflows/publish-app-images.yml` on a schedule or manually. It uses the existing `dwise-deployer` GitHub App to read the **private** SheriaLab source and successful CI jobs on the exact current `main` SHA.
4. Platform publishes the immutable image `registry.digitalocean.com/datawise/sheria-ai-backend:<full-40-character-git-sha>`, using its own `DIGITALOCEAN_TOKEN` secret. Already-published tags are **not rebuilt or overwritten**. The workflow records the pushed digest.
5. Publishing **does not deploy** to Kubernetes. Platform operations explicitly approve and dispatch the production release in `platform-gitops` after data, Chroma, S3, backup/restore, memory and ingress checks pass. Never use the production-only staging exception automatically.

## No duplicated secrets

On GitHub Free with private repositories, repository-level GitHub Actions secrets do not cross repository boundaries, and org secrets are not shared with private repos. The one-time GitHub App key and client ID live in **platform-gitops**, alongside the DO token. The GitHub App is installed with read access on SheriaLab (`Contents: Read`, `Actions: Read`). No SheriaLab GitHub secrets are needed for the central image workflow.

Configure once in `platform-gitops`:

- Repository Secret: `DEPLOYER_PRIVATE_KEY` (existing deployer App private key)
- Repository Variable: `DEPLOYER_CLIENT_ID` (existing deployer App client ID)
- Existing Repository Secret: `DIGITALOCEAN_TOKEN` (usable for DOCR push; ideally a separate scoped token in future)

Never paste these secrets into app repository workflows. If the GitHub App is installed only on platform-gitops, explicitly include `sherialab` in the installation's selected repositories and approve the new permissions.

## Verify and manually publish the first image

```bash
# In platform-gitops: after merging the central workflow and installing the App
# It only publishes once the latest main SHA has PASSING backend/frontend/required checks.
gh workflow run publish-app-images.yml \
  -R Datawise-Africa/platform-gitops --ref main \
  -f app=sheria-ai-backend

gh run list -R Datawise-Africa/platform-gitops \
  --workflow publish-app-images.yml -L 5
```

Read the run summary for the **40-character SHA** and immutable image **digest**. Confirm it exists in DOCR. If CI fails or has not run, publication is blocked. Scheduled checks repeat at approximately 30-minute intervals; GitHub may delay schedules. Manual triggering is available at any time.

## Production release (separate manual gate)

Only after migration and acceptance criteria are met, a platform operator uses the reviewed production-only release procedure:

```bash
# Example only; replace with the actual 40-char SHA reported by image publication.
gh workflow run deploy.yml -R Datawise-Africa/platform-gitops \
  --ref main -f app=sheria-ai-backend -f environment=production \
  -f tag='<VERIFIED_FULL_SHA>' -f digest='sha256:<VERIFIED_64_HEX>' \
  -f skip_staging_check=true
```

This is a high-impact action: the GitOps Helm chart performs a **pre-install Django migration** and starts workloads. Verify database restore, Chroma/media storage, secrets, backups/restore, memory, readiness and rollback before dispatching. The staging exception is not a CI bypass and production must be matched to the recorded DOCR digest. Never use a mutable `latest` tag.

## Frontend deployment

Frontend remains React Router SSR on Netlify, not a static file-only application. Connect the private `sherialab` repository to Netlify once through its Git provider integration; set the Netlify base directory to `frontend`, use the existing Netlify adapter and configure production secrets **in Netlify**, not GitHub. Keep the live Netlify production deployment on hold until the new backend and data are validated. The removed GitHub frontend deployment workflow required per-repo Netlify credentials and would have failed without them.
