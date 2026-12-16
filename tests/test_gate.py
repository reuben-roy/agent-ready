from __future__ import annotations

import json
import os
import shutil
import unittest

from test_kit import ENV, INIT, Repo, sh

ORDER = "def total(price: int, quantity: int) -> int:\n    return price * quantity\n"
TEST = """import unittest

from orders import total


class OrderTest(unittest.TestCase):
    def test_total(self) -> None:
        self.assertEqual(total(25, 3), 75)
"""
MUTATION = {
    "name": "Three items at 25 cost 75",
    "path": "orders.py",
    "before": "price * quantity",
    "after": "price + quantity",
    "check": "orders",
    "expect": "28 != 75",
}


def commit(repo: Repo, message: str = "change") -> str:
    sh(repo.root, "git", "add", ".").check_returncode()
    sh(repo.root, "git", "commit", "-qm", message, "--no-verify").check_returncode()
    return sh(repo.root, "git", "rev-parse", "HEAD").stdout.strip()


def fixture(case: unittest.TestCase, *, mutation: bool = False) -> Repo:
    repo = Repo(case)
    repo.init().check_returncode()
    repo.write("orders.py", ORDER)
    repo.write("test_orders.py", TEST)
    repo.registry([{
        "id": "orders", "tier": "commit", "layer": "test",
        "run": "python3 -B -m unittest discover", "rule": "Three items at 25 cost 75",
        "canary": {
            "path": "test_probe.py",
            "content": "import unittest\nclass Probe(unittest.TestCase):\n def test_probe(self): self.fail('probe caught')\n",
            "expect": "AssertionError: probe caught",
        },
    }])
    if mutation:
        repo.write(".agent-ready.json", json.dumps({"mutations": [MUTATION]}))
    sha = commit(repo, "accepted project")
    sh(repo.root, "git", "update-ref", "refs/agent-ready/approved", sha).check_returncode()
    return repo


class RegressionBenchmark(unittest.TestCase):
    def gate(self, repo: Repo, expected: str, *args: str) -> str:
        command = sh(repo.root, str(INIT), "gate", *args)
        output = command.stdout + command.stderr
        self.assertEqual(command.returncode, int(expected not in ("Verified", "Setup checked")), output)
        result = json.loads((repo.root / ".checks/decision.json").read_text())
        self.assertEqual(result["verdict"], expected, output)
        self.assertEqual(result["head"], sh(repo.root, "git", "rev-parse", "HEAD").stdout.strip())
        return output

    def test_automatic_mutations_challenge_changed_lines(self) -> None:
        repo = fixture(self)
        rule = {"paths": ["orders.py"], "check": "orders", "limit": 3, "expect": "AssertionError"}
        repo.write(".agent-ready.json", json.dumps({"auto_mutations": [rule]}))
        base = commit(repo)
        repo.write("orders.py", ORDER.replace("price * quantity", "(quantity) * price"))
        commit(repo)
        self.assertIn("caught a deliberate mistake", self.gate(repo, "Verified", "--base", base))
        repo.write("orders.py", ORDER.replace("    return", "    if quantity < 1:\n        return 0\n    return"))
        commit(repo)
        self.assertIn("did not detect", self.gate(repo, "Blocked", "--base", base))

    def test_compare_discovery_by_identity_even_when_counts_match(self) -> None:
        repo = fixture(self)
        script = ("import unittest\nfor suite in unittest.defaultTestLoader.discover('.'):\n"
                  " for group in suite:\n  for test in group: print(test.id())")
        rule = {"run": ["python3", "-B", "-c", script], "check": "orders", "pattern": "^(test_.+)$"}
        repo.write(".agent-ready.json", json.dumps({"discovery": [rule]}))
        base = commit(repo)
        self.assertIn("discovered 1 tests", self.gate(repo, "Verified", "--base", base))
        repo.write("test_orders.py", TEST.replace("test_total", "test_other"))
        commit(repo)
        self.assertIn("no longer discovers", self.gate(repo, "Needs your decision", "--base", base))

    def test_required_workflow_only_accepts_pins(self) -> None:
        repo = fixture(self)
        cli = (str(INIT), "required-workflow", "--repository", "example/tools", "--commit", "a" * 40, "--image")
        self.assertNotEqual(sh(repo.root, *cli, "tools:latest").returncode, 0)
        workflow = sh(repo.root, *cli, "example/tools@sha256:" + "b" * 64)
        workflow.check_returncode()
        self.assertIn("python3 -I ../tools/bin/sandbox", workflow.stdout)
        self.assertIn("merge_group", workflow.stdout)
        self.assertNotIn("TRUSTED_", workflow.stdout)
        self.assertNotIn("pull_request_target", workflow.stdout)

    def test_repair_proof_requires_specific_failure_and_restoration(self) -> None:
        repo = fixture(self)
        base = sh(repo.root, "git", "rev-parse", "HEAD").stdout
        repo.write("orders.py", ORDER.replace("*", "+"))
        repo.write("test_orders.py", TEST.replace("assertEqual(total(25, 3), 75)", "assertGreater(total(25, 3), 0)"))
        incident = commit(repo)
        failure = self.gate(repo, "Blocked")
        for detail in ("assertEqual", "assertGreater", "--repair-from", "replayed on candidate: failed"):
            self.assertIn(detail, failure)
        repo.write("orders.py", ORDER)
        repo.write("test_orders.py", TEST)
        args = ("--repair-from", incident, "orders")
        commit(repo)
        self.assertIn("permanent regression", self.gate(repo, "Unverified", *args, "11 != 24"))
        repo.write("test_orders.py", TEST + "        self.assertEqual(total(8, 3), 24)\n")
        commit(repo)
        self.gate(repo, "Unverified", *args, "unrelated")
        self.assertIn("Restored expectations rejected", self.gate(repo, "Verified", *args, "28 != 75"))
        self.assertEqual(sh(repo.root, "git", "rev-parse", "refs/agent-ready/approved").stdout, base)

    def test_weakened_test_cannot_hide_regression(self) -> None:
        repo = fixture(self)
        repo.write("orders.py", ORDER.replace("*", "+"))
        repo.write("test_orders.py", TEST.replace("assertEqual(total(25, 3), 75)", "assertGreater(total(25, 3), 0)"))
        commit(repo)
        self.assertEqual(repo.check("ci").returncode, 0)
        self.assertEqual(repo.check("--canary").returncode, 0)
        self.assertIn("previously approved tests", self.gate(repo, "Blocked"))
        decision = json.loads((repo.root / ".checks/decision.json").read_text())
        self.assertNotIn("Three items at 25 cost 75", decision["passed"])
        self.assertIn("got 28, expected 75", " ".join(decision["blocked"]))
        self.assertIn("assertGreater", (repo.root / "test_orders.py").read_text())
        self.assertEqual(sh(repo.root, "git", "status", "--porcelain").stdout, "")

    def test_compatible_change_and_new_assertion(self) -> None:
        repo = fixture(self, mutation=True)
        self.gate(repo, "Setup checked", "--setup")
        repo.write("orders.py", ORDER.replace("    return", "    if quantity < 0:\n        raise ValueError\n    return"))
        repo.write("test_orders.py", TEST + "        self.assertRaises(ValueError, total, 25, -1)\n")
        commit(repo)
        output = self.gate(repo, "Verified", "--request", "Reject <negative> orders", "--scope", "*.py")
        self.assertIn("caught a deliberate mistake", output)
        self.assertIn("Replayed 1", output)
        self.assertIn("&lt;negative&gt;", (repo.root / ".checks/decision.html").read_text())
        self.assertIn("price * quantity", (repo.root / "orders.py").read_text())

    def test_surviving_mutation_blocks_setup(self) -> None:
        repo = fixture(self, mutation=True)
        repo.write("test_orders.py", TEST.replace("assertEqual(total(25, 3), 75)", "assertGreater(total(25, 3), 0)"))
        commit(repo)
        self.assertIn("did not detect", self.gate(repo, "Blocked", "--setup"))

    def test_protection_edits_must_be_reviewed_separately(self) -> None:
        for name in ("scripts/check", "scripts/gate", "checks.json", ".agent-ready.json", ".github/workflows/ci.yml"):
            with self.subTest(name=name):
                repo = fixture(self)
                repo.write(name, "true\n")
                commit(repo)
                self.assertIn("Protected configuration changed", self.gate(repo, "Blocked"))

    def test_exact_review_allows_a_policy_upgrade_but_cannot_excuse_a_regression(self) -> None:
        repo = fixture(self)
        repo.write(".agent-ready.json", json.dumps({"review": ["sensitive/*"]}))
        reviewed = commit(repo)
        self.gate(repo, "Blocked", "--reviewed-sha", "stale")
        self.assertIn("Owner reviewed", self.gate(repo, "Verified", "--reviewed-sha", reviewed))
        repo.write("orders.py", ORDER.replace("*", "+"))
        changed = commit(repo)
        self.gate(repo, "Blocked", "--reviewed-sha", reviewed)
        self.assertIn("checks failed", self.gate(repo, "Blocked", "--reviewed-sha", changed))

    def test_missing_base_dirty_tree_and_nested_coverage(self) -> None:
        repo = fixture(self)
        self.gate(repo, "Unverified", "--base", "missing")
        repo.write("nested/pyproject.toml", "")
        self.assertIn("pending work", self.gate(repo, "Unverified"))
        commit(repo)
        self.assertIn("No test mapped", self.gate(repo, "Unverified"))
        doctor = sh(repo.root, str(INIT), "doctor")
        self.assertNotEqual(doctor.returncode, 0)
        self.assertIn("nested/pyproject.toml", doctor.stdout)

    def test_skipped_and_removed_tests(self) -> None:
        repo = fixture(self)
        repo.write("test_orders.py", TEST.replace("    def test", "    @unittest.skip('later')\n    def test"))
        commit(repo)
        self.assertIn("skipped", self.gate(repo, "Blocked"))
        (repo.root / "test_orders.py").unlink()
        commit(repo)
        self.assertIn("removed", self.gate(repo, "Blocked"))

    def test_unrequested_changes_and_suppressions(self) -> None:
        repo = fixture(self)
        repo.write("unrelated.py", "x = 1  # noqa\n")
        commit(repo)
        output = self.gate(repo, "Needs your decision", "--scope", "orders.py")
        self.assertIn("Outside the requested scope", output)
        self.assertIn("New suppression", output)

    def test_journey_requires_actual_fresh_evidence(self) -> None:
        repo = fixture(self)
        repo.write("cli.py", "from orders import total\nprint(total(25, 3))\n")
        data = json.loads((repo.root / "checks.json").read_text())
        data["checks"].append({
            "id": "checkout", "tier": "ci", "rules": [{"layer": "verify", "rule": "The CLI shows the total."}],
            "run": 'python3 cli.py > "$CHECK_ARTIFACTS_DIR/amount.txt" && grep -qx 75 "$CHECK_ARTIFACTS_DIR/amount.txt"',
        })
        repo.write("checks.json", json.dumps(data))
        policy = {
            "exceptions": {"checkout": "The pricing mutation is exercised through the unit test."},
            "journeys": [{"name": "Order total appears", "check": "checkout", "evidence": "amount.txt"}],
        }
        repo.write(".agent-ready.json", json.dumps(policy))
        commit(repo)
        self.gate(repo, "Setup checked", "--setup")
        page = (repo.root / ".checks/decision.html").read_text()
        self.assertIn('href="artifacts/checkout/amount.txt"', page)
        data["checks"][-1]["run"] = 'python3 cli.py > "$CHECK_ARTIFACTS_DIR/other.txt"'
        repo.write("checks.json", json.dumps(data))
        commit(repo)
        self.assertIn("no fresh evidence", self.gate(repo, "Unverified", "--setup"))
        self.assertFalse((repo.root / ".checks/artifacts/checkout/amount.txt").exists())

    def test_pre_push_uses_approved_gate(self) -> None:
        repo = fixture(self)
        repo.write("scripts/gate", "#!/bin/sh\nexit 0\n")
        commit(repo)
        result = sh(repo.root, ".githooks/pre-push", input_="")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Protected configuration changed", result.stdout)


class SetupSafety(unittest.TestCase):
    def test_initialization_preserves_custom_files_and_hooks(self) -> None:
        repo = Repo(self)
        repo.write("scripts/check", "owned")
        self.assertNotEqual(repo.init().returncode, 0)
        self.assertEqual((repo.root / "scripts/check").read_text(), "owned")
        self.assertFalse((repo.root / ".githooks").exists())
        other = Repo(self)
        sh(other.root, "git", "config", "core.hooksPath", ".husky")
        other.init().check_returncode()
        self.assertFalse((other.root / ".github").exists())
        other.check("--list")
        self.assertEqual(sh(other.root, "git", "config", "core.hooksPath").stdout.strip(), ".husky")

    def test_empty_disabled_stale_and_new_debt(self) -> None:
        repo = fixture(self)
        repo.check("--canary").check_returncode()
        repo.write("checks.json", (repo.root / "checks.json").read_text().replace("python3 -B -m unittest discover", "true"))
        repo.check("ci").check_returncode()
        self.assertNotIn("canary proven", (repo.root / ".checks/report.html").read_text())
        self.assertNotEqual(repo.check("--canary").returncode, 0)
        repo.check("--disable", "orders")
        self.assertNotEqual(repo.check("ci").returncode, 0)
        self.assertIn("Incomplete verification", (repo.root / ".checks/report.html").read_text())
        repo.registry([])
        for args in (("ci",), ("--canary",), ("--list",)):
            self.assertNotEqual(repo.check(*args).returncode, 0)
        self.assertNotEqual(sh(repo.root, str(INIT), "doctor").returncode, 0)
        repo.write("eslint-suppressions.json", json.dumps({"x": {"unused": {"count": 100}}}))
        self.assertEqual(sh(repo.root, "scripts/checks/baseline-ratchet").returncode, 1)

    def test_starters_cannot_claim_verification(self) -> None:
        repo = Repo(self)
        repo.init()
        sh(repo.root, str(INIT), "add", "template:verify", "template:formal").check_returncode()
        for key in ("verify-smoke", "verify-formal"):
            self.assertNotEqual(repo.check("ci", "--only", key).returncode, 0)
        self.assertNotEqual(repo.check("ci", "--only", "verify-smoke", env={**ENV, "VERIFY_SMOKE_CMD": "true"}).returncode, 0)

    def test_generated_pipeline_runs_against_trusted_base(self) -> None:
        repo = fixture(self)
        sh(repo.root, "git", "remote", "add", "origin", "git@github.com:example/demo.git")
        repo.init().check_returncode()
        workflow = (repo.root / ".github/workflows/checks.yml").read_text()
        self.assertIn("pull_request.base.sha", workflow)
        self.assertNotIn("@main", workflow)
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("persist-credentials: false", workflow)
        base = commit(repo)
        repo.write("orders.py", ORDER.replace("price * quantity", "quantity * price"))
        commit(repo)
        script = workflow.split("          set -eu\n", 1)[1].split("      - uses:", 1)[0]
        run = sh(repo.root, "sh", "-ec", script,
                 env={**ENV, "BASE": base, "REVIEWED": "", "RUNNER_TEMP": str(repo.root / ".git")})
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("Verified", run.stdout)
        if shutil.which("uvx"):
            lint = sh(repo.root, "uvx", "--from", "actionlint-py==1.7.12.25", "actionlint")
            self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)


class OwnerControls(unittest.TestCase):
    def test_local_approval_requires_exact_revision_and_verified_setup(self) -> None:
        repo = fixture(self)
        repo.write("orders.py", ORDER.replace("price * quantity", "quantity * price"))
        head = commit(repo)
        self.assertNotEqual(sh(repo.root, str(INIT), "approve", "HEAD").returncode, 0)
        approval = sh(repo.root, str(INIT), "approve", head)
        self.assertEqual(approval.returncode, 0, approval.stdout + approval.stderr)
        self.assertEqual(sh(repo.root, "git", "rev-parse", "refs/agent-ready/approved").stdout.strip(), head)
        repo.write("orders.py", ORDER.replace("*", "+"))
        bad = commit(repo)
        self.assertNotEqual(sh(repo.root, str(INIT), "approve", bad).returncode, 0)
        self.assertEqual(sh(repo.root, "git", "rev-parse", "refs/agent-ready/approved").stdout.strip(), head)

    def test_github_preview_creation_verification_and_duplicate_prevention(self) -> None:
        repo = fixture(self)
        repo.init("--github").check_returncode()
        repo.write("tools/gh", """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
route = sys.argv[4]
stored = Path('.git/existing.json')
with Path('.git/requests').open('a') as log:
    print(route, file=log)
if route.endswith('/rulesets/9'):
    print(stored.read_text())
elif route.endswith('/rulesets'):
    assert '--method' in sys.argv and 'POST' in sys.argv
    item = json.load(sys.stdin)
    assert item['rules'][-1]['parameters']['required_status_checks'] == [{'context':'checks','integration_id':15368}]
    stored.write_text(json.dumps(item))
    print('{"id":9}')
elif '/rulesets?' in route:
    print('[{"name":"Agent Ready"}]' if stored.exists() else '[]')
elif '/branches/' in route:
    print(json.dumps({'commit': {'sha': os.environ['MOCK_SHA']}}))
elif '/check-runs?' in route:
    print('{"check_runs":[{"name":"checks","conclusion":"success","app":{"id":15368}}]}')
else:
    print('{"default_branch":"main"}')
""")
        (repo.root / "tools/gh").chmod(0o755)
        env = {**ENV, "MOCK_SHA": commit(repo), "PATH": str(repo.root / "tools") + os.pathsep + ENV["PATH"]}
        cli = (str(INIT), "github-rules", "example/demo")
        self.assertEqual(sh(repo.root, *cli, env=env).returncode, 0)
        self.assertFalse((repo.root / ".git/requests").exists())
        applied = sh(repo.root, *cli, "--apply", env=env)
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        self.assertIn("Verified required Actions", applied.stdout)
        self.assertNotEqual(sh(repo.root, *cli, "--apply", env=env).returncode, 0)
        self.assertEqual((repo.root / ".git/requests").read_text().splitlines().count("repos/example/demo/rulesets"), 1)


@unittest.skipUnless(shutil.which("uv") and shutil.which("gitleaks"), "requires uv and gitleaks")
class PythonInstallation(unittest.TestCase):
    def test_complete_python_kit_with_real_tools_and_mutation(self) -> None:
        repo = Repo(self)
        repo.write(".gitignore", ".venv/\n.pytest_cache/\n.ruff_cache/\n__pycache__/\n")
        preset = (INIT.parent.parent / "presets/python/pyproject.checks.toml").read_text()
        repo.write("pyproject.toml", '[project]\nname="orders"\nversion="0.1.0"\nrequires-python=">=3.11"\n'
                   '[dependency-groups]\ndev=["pytest==8.4.2","ruff==0.14.0","basedpyright==1.31.7"]\n' + preset)
        repo.write("orders.py", ORDER)
        repo.write("tests/test_orders.py",
                   "from orders import total\n\n\ndef test_total() -> None:\n    assert total(25, 3) == 75\n")
        repo.write("tests/__init__.py", "")
        sh(repo.root, "uv", "sync", "--python", "3.13").check_returncode()
        repo.init("--github", "--with-configs").check_returncode()
        policy = json.loads((repo.root / ".agent-ready.json").read_text())
        policy["mutations"] = [{**MUTATION, "check": "pytest", "expect": "assert 28 == 75"}]
        repo.write(".agent-ready.json", json.dumps(policy))
        base = commit(repo)
        gate = sh(repo.root, str(INIT), "gate", "--setup")
        self.assertEqual(gate.returncode, 0, gate.stdout + gate.stderr)
        self.assertIn("pytest discovered 1", gate.stdout)
        self.assertIn("12 passed", gate.stdout)
        self.assertIn("11 canaries", gate.stdout)
        repo.write("orders.py", ORDER.replace("*", "+"))
        repo.write("tests/test_orders.py", (repo.root / "tests/test_orders.py").read_text().replace("== 75", "> 0"))
        commit(repo)
        verdict = sh(repo.root, str(INIT), "gate", "--base", base)
        self.assertNotEqual(verdict.returncode, 0)
        self.assertIn("previously approved tests", verdict.stdout, verdict.stdout + verdict.stderr)
