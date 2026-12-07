#!/bin/sh
# Read-only version and isolation audit for King NAS MoonTVPlus preview.
set -eu
EXPECTED="${1:-}"
PREVIEW=moontv-v21-preview
ROOT=/vol2/1000/Docker/moontvplus-v21-preview
case "$EXPECTED" in
  ghcr.io/564262328/moontvplus-custom:preview-v21-pr5-*) ;;
  *) echo "usage: sh verify-v21-preview.sh GHCR_PREVIEW_TAG" >&2; exit 2 ;;
esac
command -v docker >/dev/null 2>&1 || exit 2
[ -f "$ROOT/preview.env" ] || { echo "Preview env missing" >&2; exit 3; }
[ -d "$ROOT/data" ] || { echo "Preview data missing" >&2; exit 3; }
CURRENT="$(docker inspect -f '{{.Config.Image}}' "$PREVIEW")" || exit 3
RUNNING="$(docker inspect -f '{{.State.Running}}' "$PREVIEW")" || exit 3
echo "Expected: $EXPECTED"
echo "Running:  $CURRENT"
echo "Running state: $RUNNING"
echo "Preview binds:"
docker port "$PREVIEW" 3000 || exit 3
echo "Production status:"
docker inspect -f '{{.Name}} {{.State.Running}}' moontv-core || exit 3
[ "$CURRENT" = "$EXPECTED" ] || {
  echo "VERSION_MISMATCH: Screenshot cannot validate requested build." >&2
  exit 10
}
[ "$RUNNING" = true ] || { echo "Preview is not running." >&2; exit 11; }
echo "VERSION_MATCH: preview is running the expected immutable GHCR tag."
