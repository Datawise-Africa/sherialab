# Existing platform-gitops integration — required review before SheriaLab rollout

Reference audited: latest shared `platform-gitops(3).zip`. This document does
not mutate or install anything in the separate repository.

## Already compatible

| Contract | Confirmed setting |
|---|---|
| Helm app name | `sheria-ai-backend` |
| DOCR image | `registry.digitalocean.com/datawise/sheria-ai-backend:<sha7>` |
| Backend entrypoint | `sheria-entrypoint api` and `sheria-entrypoint worker` |
| Django | `config.settings.production`; `postgres` service, `sheria` DB/role |
| Redis | `redis:6379`, cache db2, broker db0, results db1 |
| Production ingress | `api.sherialab.com` |
| Frontend origin | `https://sherialab.com` (verify actual Netlify site) |
| App Secret | GitOps repo `SHERIA_AI_BACKEND_ENV_PRODUCTION` → `sheria-ai-backend-env` |
| Data mounts | Chroma, media, private_media and Hugging Face cache |
| Database migrations | pre-install / pre-upgrade Helm Job |

## Required platform change: retain application volume

In `apps/sheria-ai-backend/values.yaml`, under `persistence`, add:

```yaml
persistence:
  enabled: true
  storageClass: do-block-storage-retain
  size: 10Gi
  # keep the existing mounts: do not replace the whole map
```

The provided `values.yaml` has `persistence.enabled: true` and `size: 10Gi`
but does not explicitly select the Retain StorageClass. Kubernetes default
`do-block-storage` has reclaim policy **Delete**; for Chroma and user-uploaded
media, it is safer to choose the existing `do-block-storage-retain` class.
Included patch: `deploy/patches/platform-gitops-sheria-retain.patch`. From a clean **separate** `platform-gitops` checkout, run `git apply --check /path/to/sherialab/deploy/patches/platform-gitops-sheria-retain.patch`, then `git apply ...` on a feature branch and open a PR. Apply by PR **before first app PVC**; changing it after PVC binding does not
magically change the existing PersistentVolume's reclaim policy. Confirm
`kubectl get pvc,pv -n production` and actual PV reclaim policy.

## Verify application architecture and resource pressure

- Two 2 GB nodes; API requests 1536 MiB, limit 3 GiB, plus Celery worker and
  platform overhead. Validate actual node allocatable memory/scheduling and
  consider larger workers before production release.
- The current worker template mounts **no application PVC**. Inspection of
  current `backend/apps/marketplace/tasks.py` found email/DB work only, so
  no worker mount is presently required. New Chroma/file tasks change that.
  Do not simply mount a RWO PVC from another node (Multi-Attach).
- Confirm migrations run with valid secret and DB role, private upload
  permissions, `runAsNonRoot`, PodSecurity warnings, startup probes and TLS.
- Confirm `SHERIA_AI_BACKEND_ENV_PRODUCTION` contains original encryption keys,
  actual role password, Groq/S3/email secrets and `BFF_PROXY_SECRET` matching
  Netlify SSR; do not use new blank placeholders.
- Helm first install may roll back StatefulSet while leaving PVC; migrations
  may have applied and are not rolled back automatically.
- Validate backup CronJob execution **and restore** before real data import;
  audit pipeline error handling, retention and permissions.
- The production-only manual `skip_staging_check=true` is an exception to
  staging promotion, not a substitute for integration testing or digest pinning.
  Record the published DOCR digest, the deployed container `imageID` and an
  approved rollback artifact. Consider a chart enhancement to deploy by exact
  immutable digest during this staging-free period.
- The existing GitOps on-push chart/app config change can redeploy installed
  apps. Coordinate any platform GitOps merge during cutover; ensure no
  unintended production release occurs.

## DNS

`api.sherialab.com` resolves to ingress load-balancer IP `168.144.193.29` per
operator's Nov 27 verification. Check that DNS does not divert an already-live
frontend. DNS matching alone does not prove TLS or backend readiness.
