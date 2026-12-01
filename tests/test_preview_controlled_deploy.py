#!/usr/bin/env python3
"""Pure offline checks for NAS PR #5 preview autonomous promotion."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "controlled_preview", ROOT / "nas" / "preview-controlled-deploy.py"
)
controller = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(controller)

SHA = "a" * 40

def pr(**overrides):
    data = {
        "number": 5, "state": "open", "merged": False,
        "head": {"sha": SHA, "ref": controller.BRANCH, "repo": {"full_name": controller.REPO}},
    }
    data.update(overrides)
    return data

def run(name, conclusion="success", status="completed", sha=SHA, event="pull_request", run_id=10):
    return {"name": name, "head_sha": sha, "event": event, "status": status,
            "conclusion": conclusion, "created_at": "2026-12-01T10:00:00Z", "id": run_id}

class ControllerTests(unittest.TestCase):
    def test_only_same_sha_two_completed_successful_pr_workflows_promote(self):
        runs = [run(name) for name in controller.EXPECTED_WORKFLOWS]
        self.assertEqual(controller.verified_candidate(pr(), runs), SHA)

    def test_one_missing_or_failed_check_blocks(self):
        names = sorted(controller.EXPECTED_WORKFLOWS)
        for rows in [
            [run(names[0])],
            [run(names[0]), run(names[1], conclusion="failure")],
            [run(names[0]), run(names[1], status="in_progress", conclusion=None)],
            [run(names[0]), run(names[1], sha="b" * 40)],
            [run(names[0]), run(names[1], event="workflow_dispatch")],
        ]:
            with self.subTest(rows=rows), self.assertRaises(controller.Blocked):
                controller.verified_candidate(pr(), rows)

    def test_later_failed_rerun_cannot_be_overridden_by_earlier_success(self):
        names = sorted(controller.EXPECTED_WORKFLOWS)
        rows = [run(names[0]), run(names[1]),
                run(names[1], status="completed", conclusion="failure", run_id=11)]
        with self.assertRaises(controller.Blocked):
            controller.verified_candidate(pr(), rows)

    def test_fork_merged_or_wrong_branch_is_rejected(self):
        good = [run(name) for name in controller.EXPECTED_WORKFLOWS]
        for bad in [
            pr(state="closed"),
            pr(merged=True),
            pr(head={"sha": SHA, "ref": controller.BRANCH, "repo": {"full_name": "evil/fork"}}),
            pr(head={"sha": SHA, "ref": "main", "repo": {"full_name": controller.REPO}}),
            pr(head={"sha": "../../etc", "ref": controller.BRANCH, "repo": {"full_name": controller.REPO}}),
        ]:
            with self.subTest(bad=bad), self.assertRaises(controller.Blocked):
                controller.verified_candidate(bad, good)

    def test_preview_only_docker_targets_and_audited_immutable_upgrade(self):
        code = (ROOT / "nas" / "preview-controlled-deploy.py").read_text()
        self.assertIn('UPGRADE_AUDITED_SHA = "7abc9836d0d80177e333593809afacba2e717c02"', code)
        self.assertIn('"moontv-v21-preview"', code)
        self.assertIn('TAG_PREFIX = "ghcr.io/564262328/moontvplus-custom:preview-v21-pr5-"', code)
        self.assertIn('fcntl.flock(', code)
        self.assertIn('blocked_sha', code)
        self.assertNotIn('docker rm -f moontv-core', code)
        self.assertNotIn('"docker", "restart", PRODUCTION', code)
        self.assertNotIn('shell=True', code)

    def test_installer_is_once_and_backs_up_existing_crontab(self):
        installer = (ROOT / "nas" / "install-preview-controlled-deploy.sh").read_text()
        self.assertIn('crontab -l > "$BACKUP"', installer)
        self.assertIn('python3 "$TEMP" --check', installer)
        self.assertIn('*/15 * * * *', installer)
        self.assertIn('ALREADY_INSTALLED', installer)
        self.assertNotIn('moontv-core restart', installer)

if __name__ == "__main__":
    unittest.main()
