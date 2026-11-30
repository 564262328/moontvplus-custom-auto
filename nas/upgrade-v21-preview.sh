#!/bin/sh
# Isolated MoonTV V2.1 preview upgrade. Production containers are never targeted.
set -eu
umask 077
IMAGE="\${1:-}"
case "$IMAGE" in
  ghcr.io/564262328/moontvplus-custom:preview-v21-pr5-*) ;;
  *) echo "ERROR: preview tag required; refusing stable." >&2; exit 2 ;;
esac
ROOT=/vol2/1000/Docker/moontvplus-v21-preview
NAME=moontv-v21-preview
BACKUP=moontv-v21-preview-rollback
PORT=18081
for cmd in docker curl timeout; do command -v "$cmd" >/dev/null || exit 2; done
[ -f "$ROOT/preview.env" ] && [ -d "$ROOT/data" ] || {
  echo "ERROR: isolated preview configuration missing." >&2; exit 3;
}
grep -qx 'USERNAME=preview' "$ROOT/preview.env" || exit 3
grep -qx 'NEXT_PUBLIC_STORAGE_TYPE=d1' "$ROOT/preview.env" || exit 3
docker inspect "$NAME" >/dev/null 2>&1 || {
  echo "ERROR: existing preview container not found." >&2; exit 3;
}
if docker inspect "$BACKUP" >/dev/null 2>&1; then
  echo "ERROR: existing rollback container must be reviewed first." >&2; exit 4
fi
OLD="$(docker inspect -f '{{.Config.Image}}' "$NAME")"
case "$OLD" in ghcr.io/564262328/moontvplus-custom:preview-v21-pr5-*) ;;
  *) echo "ERROR: existing container image unexpected." >&2; exit 4 ;;
esac
if [ "$IMAGE" = "$OLD" ]; then echo "Preview already on requested image."; exit 0; fi

pull_preview() {
  HELPER=quay.io/skopeo/stable:latest
  docker image inspect "$HELPER" >/dev/null 2>&1 ||
    timeout 240 docker pull "$HELPER" || return 1
  echo "Skopeo preview-only import via proxy..."
  if timeout 1200 docker run --rm --network host \
    -e HTTP_PROXY=http://127.0.0.1:7890 \
    -e HTTPS_PROXY=http://127.0.0.1:7890 \
    -e ALL_PROXY=http://127.0.0.1:7890 \
    -e NO_PROXY=localhost,127.0.0.1,::1 \
    -v /var/run/docker.sock:/var/run/docker.sock \
    "$HELPER" copy --retry-times 10 --retry-delay 10s \
    --image-parallel-copies 1 "docker://$IMAGE" "docker-daemon:$IMAGE"; then return 0; fi
  echo "Proxy failed, falling back to direct Skopeo..."
  timeout 600 docker run --rm --network host \
    -e HTTP_PROXY= -e HTTPS_PROXY= -e ALL_PROXY= \
    -e http_proxy= -e https_proxy= -e all_proxy= \
    -v /var/run/docker.sock:/var/run/docker.sock \
    "$HELPER" copy --retry-times 10 --retry-delay 10s \
    --image-parallel-copies 1 "docker://$IMAGE" "docker-daemon:$IMAGE"
}
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  pull_preview || { echo "ERROR: import failed; original preview unchanged." >&2; exit 5; }
fi
docker image inspect "$IMAGE" >/dev/null 2>&1 || exit 5

RESTORE=0
recover() {
  code=$?
  trap - EXIT INT TERM
  if [ "$RESTORE" -eq 1 ]; then
    echo "Preview upgrade failed; trying to restore previous preview..." >&2
    docker rm -f "$NAME" >/dev/null 2>&1 || true
    if docker inspect "$BACKUP" >/dev/null 2>&1; then
      docker rename "$BACKUP" "$NAME" || true
      docker start "$NAME" >/dev/null 2>&1 || true
    fi
  fi
  exit "$code"
}
trap recover EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker stop "$NAME" >/dev/null
RESTORE=1
docker rename "$NAME" "$BACKUP"
docker run -d --name "$NAME" --restart unless-stopped \
  --security-opt no-new-privileges -p "$PORT:3000" \
  --env-file "$ROOT/preview.env" -v "$ROOT/data:/app/.data" \
  "$IMAGE" >/dev/null

ok=0
i=0
while [ "$i" -lt 45 ]; do
  code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:$PORT/" 2>/dev/null || true)"
  case "$code" in 200|301|302|307|308) ok=1; break ;; esac
  i=$((i+1))
  sleep 2
done
if [ "$ok" -ne 1 ]; then
  echo "ERROR: preview HTTP health check failed." >&2
  docker logs --tail 50 "$NAME" >&2 || true
  exit 8
fi
RESTORE=0
trap - EXIT INT TERM
echo "V2.1 PREVIEW UPGRADE PASS HTTP=$code"
echo "Rollback container retained: $BACKUP (stopped)"
echo "Preview: http://KING_NAS_IP:$PORT/"
echo "Production: untouched"
