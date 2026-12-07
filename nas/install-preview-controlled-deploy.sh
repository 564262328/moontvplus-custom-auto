#!/bin/sh
# One-time opt-in for CI-gated PR #5 preview auto-deploy. Never changes production.
set -eu
umask 077
SHA="$1"
case "$SHA" in
  *[!0-9a-f]*|'') echo "ERROR: expected full audited Git commit SHA" >&2; exit 2 ;;
esac
[ "$(printf %s "$SHA" | wc -c)" -eq 40 ] || { echo "ERROR: expected 40-char SHA" >&2; exit 2; }
ROOT=/vol2/1000/Docker/moontvplus-v21-preview
CTRL="$ROOT/controlled-deploy"
RUNNER="$CTRL/preview-controlled-deploy.py"
MARK='# moontv-v21-preview-controlled-deploy'
for cmd in docker curl python3 crontab; do command -v "$cmd" >/dev/null 2>&1 || exit 2; done
[ -f "$ROOT/preview.env" ] && [ -d "$ROOT/data" ] || {
  echo "ERROR: preview state missing; nothing installed" >&2; exit 3;
}
[ "$(docker inspect -f '{{.State.Running}}' moontv-core)" = true ] || exit 3
[ "$(docker inspect -f '{{.State.Running}}' moontv-v21-preview)" = true ] || exit 3

mkdir -p "$CTRL"
chmod 700 "$CTRL"
TEMP="$CTRL/.runner-download-$$"
trap 'rm -f "$TEMP"' EXIT HUP INT TERM
RAW="https://raw.githubusercontent.com/564262328/moontvplus-custom-auto/$SHA/nas/preview-controlled-deploy.py"
if ! curl -fsSL --retry 2 --connect-timeout 10 --max-time 50 "$RAW" -o "$TEMP"; then
  echo "Direct GitHub download failed; trying King localhost proxy..."
  curl -fsSL --retry 2 --connect-timeout 10 --max-time 50 \
    --proxy http://127.0.0.1:7890 "$RAW" -o "$TEMP"
fi
python3 -m py_compile "$TEMP"
chmod 700 "$TEMP"

# Preview CI must be successful before enabling an autonomous deployment.
python3 "$TEMP" --check || {
  echo "ERROR: preflight not clean, cron NOT installed" >&2
  exit 4
}
mv "$TEMP" "$RUNNER"

BACKUP="$CTRL/crontab-before-preview-auto-$(date +%Y%m%d%H%M%S).txt"
crontab -l > "$BACKUP" 2>/dev/null || : > "$BACKUP"
chmod 600 "$BACKUP"
if grep -Fq "$MARK" "$BACKUP"; then
  echo "ALREADY_INSTALLED: preview controller cron exists; no duplicate added"
  echo "Runner refreshed: $RUNNER"
  exit 0
fi

ENTRY="*/15 * * * * /usr/bin/python3 $RUNNER --once >> $CTRL/deploy.log 2>&1 $MARK"
{
  cat "$BACKUP"
  printf '\n%s\n' "$ENTRY"
} | crontab -
echo "INSTALLED: CI-gated preview auto-deploy every 15 minutes"
echo "Runner: $RUNNER"
echo "Cron backup: $BACKUP"
echo "Log: $CTRL/deploy.log"
echo "Production moontv-core: untouched"
echo "Rollback: audited upgrade helper + blocked_sha prevents repeat failure"
