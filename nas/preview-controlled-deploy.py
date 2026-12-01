#!/usr/bin/env python3
"""King NAS: pinned-code, fail-closed, preview-only CI -> deployment controller.

Run with --check for dry-run or --once from cron. No production or CMS writes.
The audited upgrade helper is always loaded from a FIXED reviewed commit, not
the new candidate under deployment.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

REPO = "564262328/moontvplus-custom-auto"
BRANCH = "feat/cinematic-home-v21-20261127"
PR = 5
UPGRADE_AUDITED_SHA = "7abc9836d0d80177e333593809afacba2e717c02"
TAG_PREFIX = "ghcr.io/564262328/moontvplus-custom:preview-v21-pr5-"
EXPECTED_WORKFLOWS = {
    "Validate cinematic homepage V2.1 (PR)",
    "Validate custom UI against upstream (PR)",
}
ROOT = Path("/vol2/1000/Docker/moontvplus-v21-preview")
STATE_DIR = ROOT / "controlled-deploy"
STATE_FILE = STATE_DIR / "state.json"
LOCK_FILE = STATE_DIR / "controller.lock"
SCRIPT_FILE = STATE_DIR / "audited-upgrade.sh"
PREVIEW = "moontv-v21-preview"
BACKUP = "moontv-v21-preview-rollback"
PRODUCTION = "moontv-core"
API_BASE = "https://api.github.com/repos/" + REPO
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class Blocked(RuntimeError):
    pass


def get_json(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": "moontv-preview-controlled-deploy/1", "Accept": "application/vnd.github+json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except (OSError, ValueError):
        # King has a local HTTP proxy; cron has no inherited interactive proxy
        # environment. Fallback is limited to the same public GitHub API URL.
        result = subprocess.run(
            ["curl", "-fsSL", "--max-time", "25", "--proxy",
             "http://127.0.0.1:7890", "-H", "Accept: application/vnd.github+json",
             url], capture_output=True, text=True, timeout=35,
        )
        if result.returncode != 0:
            raise Blocked("GitHub API unreachable (direct and local proxy)")
        return json.loads(result.stdout)


def verified_candidate(pr, runs):
    head = pr.get("head") or {}
    repo = (head.get("repo") or {}).get("full_name")
    sha = head.get("sha", "")
    if pr.get("number") != PR or pr.get("state") != "open":
        raise Blocked("PR #5 is not open")
    if repo != REPO or head.get("ref") != BRANCH or not SHA_RE.fullmatch(sha):
        raise Blocked("Unexpected repository, branch or SHA")
    if pr.get("merged"):
        raise Blocked("Merged PR is outside preview-only scope")
    matches = {}
    for run in runs:
        if run.get("head_sha") != sha or run.get("event") != "pull_request":
            continue
        name = run.get("name")
        if name not in EXPECTED_WORKFLOWS:
            continue
        # Require the latest attempt for each workflow, not any old success.
        previous = matches.get(name)
        if previous is None or (run.get("created_at", ""), run.get("id", 0)) > (
            previous.get("created_at", ""), previous.get("id", 0)
        ):
            matches[name] = run
    for name in EXPECTED_WORKFLOWS:
        run = matches.get(name)
        if not run or run.get("status") != "completed" or run.get("conclusion") != "success":
            raise Blocked("Required CI not successful: " + name)
    return sha


def command(args, timeout=35):
    result = subprocess.run(
        args, capture_output=True, text=True, timeout=timeout, check=False,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if result.returncode != 0:
        raise Blocked("{} failed (rc={}): {}".format(
            args[0], result.returncode, (result.stderr or result.stdout)[-450:]
        ))
    return result.stdout.strip()


def inspect(name, field):
    return command(["docker", "inspect", "-f", field, name])


def ensure_isolated_preview():
    if not (ROOT / "preview.env").is_file() or not (ROOT / "data").is_dir():
        raise Blocked("Preview state incomplete")
    env_text = (ROOT / "preview.env").read_text(encoding="utf-8")
    for line in ["USERNAME=preview", "NEXT_PUBLIC_STORAGE_TYPE=d1",
                 "SQLITE_DB_PATH=/app/.data/moontv-v21.db"]:
        if line not in env_text.splitlines():
            raise Blocked("Unexpected preview environment")
    if inspect(PRODUCTION, "{{.State.Running}}") != "true":
        raise Blocked("Production not healthy/running; refusing any deployment")
    if inspect(PREVIEW, "{{.State.Running}}") != "true":
        raise Blocked("Preview not currently running")
    current = inspect(PREVIEW, "{{.Config.Image}}")
    if not current.startswith(TAG_PREFIX) or not re.fullmatch(r"[0-9a-f]{12}", current[len(TAG_PREFIX):]):
        raise Blocked("Preview image outside PR5 immutable tag scope")
    ports = command(["docker", "port", PREVIEW, "3000"])
    if "18081" not in ports:
        raise Blocked("Unexpected preview port mapping")
    return current


def load_state():
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except (ValueError, OSError):
        raise Blocked("State file corrupted; manual review required")


def save_state(data):
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".state-", dir=str(STATE_DIR))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, STATE_FILE)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def archive_old_backup():
    # The audited upgrade helper refuses an existing rollback container.
    exists = subprocess.run(["docker", "inspect", BACKUP], capture_output=True).returncode == 0
    if not exists:
        return
    old_image = inspect(BACKUP, "{{.Config.Image}}")
    if inspect(BACKUP, "{{.State.Running}}") != "false":
        raise Blocked("Rollback container is unexpectedly running")
    if not old_image.startswith(TAG_PREFIX):
        raise Blocked("Rollback container is outside preview-only scope")
    archived = "moontv-v21-preview-archive-{}".format(old_image[len(TAG_PREFIX):])
    duplicate = subprocess.run(["docker", "inspect", archived], capture_output=True).returncode == 0
    if duplicate:
        # A previous rollback container from the same image might already have
        # been archived. Retain both, and never overwrite a container.
        archived = archived + "-" + time.strftime("%Y%m%d%H%M%S", time.gmtime())
        still_exists = subprocess.run(["docker", "inspect", archived], capture_output=True).returncode == 0
        if still_exists:
            raise Blocked("Rollback archive collision, refusing overwrite: " + archived)
    command(["docker", "rename", BACKUP, archived])
    print("Archived previous rollback:", archived, flush=True)


def obtain_audited_helper():
    url = ("https://raw.githubusercontent.com/" + REPO + "/" +
           UPGRADE_AUDITED_SHA + "/nas/upgrade-v21-preview.sh")
    req = urllib.request.Request(url, headers={"User-Agent": "moontv-controlled-deploy/1"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            helper = r.read(30000)
    except OSError:
        result = subprocess.run(
            ["curl", "-fsSL", "--max-time", "35", "--proxy",
             "http://127.0.0.1:7890", url],
            capture_output=True, timeout=45,
        )
        if result.returncode != 0:
            raise Blocked("Pinned upgrade helper unreachable (direct and proxy)")
        helper = result.stdout[:30000]
    if not helper.startswith(b"#!/bin/sh\n") or b"moontv-v21-preview-rollback" not in helper:
        raise Blocked("Audited helper content invalid")
    SCRIPT_FILE.write_bytes(helper)
    os.chmod(SCRIPT_FILE, 0o700)
    command(["sh", "-n", str(SCRIPT_FILE)])


def verify_after_deploy(image):
    if inspect(PREVIEW, "{{.Config.Image}}") != image:
        raise Blocked("New preview image mismatch")
    if inspect(PREVIEW, "{{.State.Running}}") != "true":
        raise Blocked("New preview container not running")
    if inspect(PRODUCTION, "{{.State.Running}}") != "true":
        raise Blocked("Production unexpectedly unavailable")
    port = command(["docker", "port", PREVIEW, "3000"])
    if "18081" not in port:
        raise Blocked("Unexpected new preview port")
    # Use HTTP health; browser playback remains a separate acceptance gate.
    code = command(["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}",
                    "--max-time", "8", "http://127.0.0.1:18081/"], timeout=15)
    if code not in ("200", "301", "302", "307", "308"):
        raise Blocked("Preview HTTP failed: " + code)


def safe_restore_after_postcheck(candidate_image, previous_image):
    """Restore only our own newly created candidate when an audited backup exists.

    The backup and candidate identities must be exact. On any mismatch, stop
    without removing containers. This is not a general-purpose Docker repair.
    """
    if inspect(PREVIEW, "{{.Config.Image}}") != candidate_image:
        raise Blocked("Rollback refused: current preview is no longer our candidate")
    if inspect(BACKUP, "{{.Config.Image}}") != previous_image:
        raise Blocked("Rollback refused: previous image identity mismatch")
    if inspect(BACKUP, "{{.State.Running}}") != "false":
        raise Blocked("Rollback refused: backup unexpectedly running")
    quarantined = "moontv-v21-preview-failed-" + candidate_image[len(TAG_PREFIX):]
    if subprocess.run(["docker", "inspect", quarantined], capture_output=True).returncode == 0:
        raise Blocked("Rollback refused: quarantine name already exists")
    # Preserve the failed candidate rather than deleting evidence. It must be
    # stopped before renaming, otherwise it continues owning port 18081.
    command(["docker", "stop", PREVIEW], timeout=40)
    command(["docker", "rename", PREVIEW, quarantined])
    command(["docker", "rename", BACKUP, PREVIEW])
    command(["docker", "start", PREVIEW], timeout=40)
    verify_after_deploy(previous_image)
    print("ROLLBACK_PASS: restored previous isolated preview; failed candidate preserved:", quarantined, flush=True)


def controller_status():
    """Read-only operator status. Never prints preview passwords or tokens."""
    state = load_state()
    current = ensure_isolated_preview()
    print("RUNNING_IMAGE:", current)
    print("LAST_SUCCESS:", state.get("last_success_sha", "unknown"))
    print("BLOCKED_SHA:", state.get("blocked_sha") or "none")
    print("LAST_FAILURE:", state.get("last_failure", "none"))
    return 0


def run(check_only):
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    with LOCK_FILE.open("a+") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("ALREADY_RUNNING: deployment controller skipped")
            return 0
        current = ensure_isolated_preview()
        state = load_state()
        pr = get_json(API_BASE + "/pulls/5")
        head_sha = (pr.get("head") or {}).get("sha", "")
        if not SHA_RE.fullmatch(head_sha):
            raise Blocked("Bad PR head")
        runs = get_json(API_BASE + "/actions/runs?event=pull_request&head_sha=" + head_sha + "&per_page=100")
        try:
            candidate = verified_candidate(pr, runs.get("workflow_runs", []))
        except Blocked as error:
            if str(error).startswith("Required CI not successful:"):
                # The cron stays armed while a new commit is building, with
                # zero deployment and no user intervention required.
                print("PENDING_CI: no deployment until both checks succeed", flush=True)
                return 0
            raise
        image = TAG_PREFIX + candidate[:12]
        print("CURRENT:", current, "CANDIDATE:", image, flush=True)
        if current == image:
            print("UP_TO_DATE: no deployment needed", flush=True)
            return 0
        if state.get("blocked_sha") == candidate:
            print("BLOCKED_SHA: previous failed deployment; wait for a new verified commit", flush=True)
            return 0
        if check_only:
            print("DRY_RUN_READY: CI verified, no change made", flush=True)
            return 0

        # Protect against overwriting a user-managed rollback/corrupt state.
        helper_succeeded = False
        previous_image = current
        try:
            obtain_audited_helper()
            archive_old_backup()
            print("DEPLOYING ONLY:", PREVIEW, image, flush=True)
            result = subprocess.run(
                ["sh", str(SCRIPT_FILE), image],
                capture_output=True, text=True, timeout=1900,
            )
            print((result.stdout or "")[-3000:], flush=True)
            if result.returncode:
                raise Blocked("Audited preview upgrade returned {}: {}".format(
                    result.returncode, (result.stderr or "")[-700:]
                ))
            helper_succeeded = True
            verify_after_deploy(image)
            state.update({"last_success_sha": candidate, "blocked_sha": None,
                          "last_success_utc": int(time.time()), "last_image": image})
            save_state(state)
            print("DEPLOYMENT_PASS: preview-only CI-gated image verified", flush=True)
            return 0
        except Exception as error:
            failure = str(error)
            if helper_succeeded:
                # The upgrade helper already passed its own HTTP health check;
                # only a later post-check failure is eligible for this rollback.
                try:
                    safe_restore_after_postcheck(image, previous_image)
                except Exception as recovery_error:
                    failure += "; ROLLBACK_NEEDS_REVIEW: " + str(recovery_error)
            state.update({"blocked_sha": candidate, "last_failure": failure[-500:],
                          "last_failure_utc": int(time.time())})
            save_state(state)
            print("DEPLOYMENT_BLOCKED:", failure, file=sys.stderr, flush=True)
            return 3


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="Read-only inspect GitHub and NAS")
    group.add_argument("--once", action="store_true", help="One CI-gated deployment cycle")
    group.add_argument("--status", action="store_true", help="Read-only NAS deployment state")
    args = parser.parse_args()
    try:
        if args.status:
            return controller_status()
        return run(args.check)
    except (Blocked, OSError, urllib.error.URLError, subprocess.TimeoutExpired) as error:
        print("FAIL_CLOSED:", str(error), file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
