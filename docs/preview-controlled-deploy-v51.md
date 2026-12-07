# V5.1 preview controlled-deploy runbook

## Scope
Only `moontv-v21-preview` bound to host port 18081 and its dedicated
`/vol2/1000/Docker/moontvplus-v21-preview` directory. This controller is
**not** a replacement for the production MoonTV updater, and must not manage
`moontv-core`, `moontv-kvrocks`, or port 18082.

## Deployment gate
The NAS cron-installed controller runs every 15 minutes. It evaluates the
current unmerged PR #5 SHA and requires both GitHub PR validation workflows to
have completed successfully **for that same SHA**. It never merges PRs and
never upgrades if CI is still pending or failed. It uses a fixed independently
reviewed upgrade script from
`7abc9836d0d80177e333593809afacba2e717c02`, not a script downloaded from
the new PR head.

## What health means
- Source repository/PR/head SHA and two CI runs agree.
- Existing preview env, running container, image identity and port agree.
- New preview image and port agree after upgrade.
- New container serves an allowed HTTP response on loopback.
- The production container is still running.

This **does not** prove playable CMS media, HLS/CORS, browser performance,
real codec support or data correctness. Browser acceptance remains separate.

## Fault handling
1. Failed helper's own HTTP readiness: original audited helper attempts
   restoration using the stopped preview backup container.
2. Helper success but controller's subsequent postcheck fails: V5.1 restores
   only if the running image is exactly this candidate, the rollback image
   equals the recorded previous preview, and the rollback container is stopped.
   Any mismatch results in fail-closed, without destructive recovery.
3. Failed deployment SHA is recorded as blocked; the next cron run does not
   reattempt that exact SHA. A new commit with green CI may proceed.
4. Concurrent controller invocations are skipped via nonblocking file lock.
5. Previous rollback archives are preserved even if a prior archive of that
   same image exists. No existing archive is overwritten.
6. Process termination or Docker daemon failure during a critical rename
   may require manual recovery. Do not infer successful rollback from a CI
   or HTTP dashboard status.

## Read-only status
After installing the V5.1 controller version:

```sh
python3 /vol2/1000/Docker/moontvplus-v21-preview/controlled-deploy/preview-controlled-deploy.py --status
tail -n 50 /vol2/1000/Docker/moontvplus-v21-preview/controlled-deploy/deploy.log
docker inspect -f '{{.Config.Image}} {{.State.Running}}' moontv-v21-preview
```

All commands above are read-only.

## Controller code upgrades
The installer is an explicit control-plane opt-in; it safely refreshes the
local controller binary only after `--check`, without creating duplicate
crontab entries. Normal PR image releases do not need controller refreshes.
Do **not** silently self-update a NAS controller from the latest mutable
development branch: that grants newly committed source code host-level
Docker privileges before independent review.
