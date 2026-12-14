from __future__ import annotations

import hashlib
import json
import os
import unittest

from test_gate import ORDER, TEST, commit, fixture
from test_kit import ENV, INIT, Repo, sh


class Quality(unittest.TestCase):
    def test_web_entry_point_needs_a_user_journey(self) -> None:
        repo = Repo(self)
        repo.write("package.json", '{"scripts": {"test": "vitest run"}}')
        repo.write("index.html", "<button>Pay</button>")
        repo.init().check_returncode()
        result = sh(repo.root, str(INIT), "doctor")
        self.assertIn("Found a web entry point", result.stdout)
        self.assertNotEqual(result.returncode, 0)
        check: dict[str, object] = {"id": "checkout", "run": "scripts/verify-checkout", "tier": "ci",
                 "rules": [{"layer": "verify", "rule": "Can pay", "canary": {
                     "path": "error.txt", "content": "failure", "expect": "payment error"}}]}
        data = json.loads((repo.root / "checks.json").read_text())
        repo.registry([*data["checks"], check])
        policy = json.loads((repo.root / ".agent-ready.json").read_text())
        policy["journeys"] = [{"name": "Can pay", "check": "checkout", "evidence": "receipt.txt"}]
        repo.write(".agent-ready.json", json.dumps(policy))
        http = sh(repo.root, str(INIT), "doctor")
        self.assertNotEqual(http.returncode, 0)
        self.assertIn("HTTP checks alone", http.stdout)
        self.assertIn("No local owner-approved baseline", http.stdout)
        repo.write("scripts/verify-browser.json", json.dumps({
            "driver": "browser", "serve": "dist", "initial": "cart", "state": "#result",
            "steps": [{"event": "pay", "click": "button"}], "transitions": {"cart": {"pay": "paid"}},
        }))
        sh(repo.root, str(INIT), "add", "browser").check_returncode()
        policy = json.loads((repo.root / ".agent-ready.json").read_text())
        self.assertEqual(policy["journeys"][0]["evidence"], "receipt.txt")
        self.assertIn("browser needs a working canary", sh(repo.root, str(INIT), "doctor").stdout)
        self.assertNotEqual(sh(repo.root, str(INIT), "add", "browser").returncode, 0)
        repo.write(".checks-boundaries.json", '{"rules":[{"from":["src/**"],"forbid":[false]}]}')
        self.assertNotEqual(repo.check("commit", "--only", "boundary").returncode, 0)

    def test_native_browser_and_upgrade(self) -> None:
        repo = Repo(self)
        repo.write("package.json", '{"scripts":{"test":"vitest run","e2e":"playwright test","build":"vite build"}}')
        repo.write("index.html", "<button>Pay</button>")
        repo.init("--github").check_returncode()
        self.assertIn("playwright install --with-deps", (repo.root / ".github/workflows/checks.yml").read_text())
        data = json.loads((repo.root / "checks.json").read_text())
        checks = {c["id"]: c for c in data["checks"]}
        self.assertIn("--suite", checks["browser"]["run"])
        checks["eslint"]["rules"].extend(checks.pop("boundary")["rules"])
        build = checks.pop("build")
        build["id"] = "smoke"
        checks["smoke"] = build
        repo.registry(list(checks.values()))
        policy = (repo.root / ".agent-ready.json").read_text()
        registry = (repo.root / "checks.json").read_text()
        sh(repo.root, str(INIT), "add", "core").check_returncode()
        self.assertEqual(policy, (repo.root / ".agent-ready.json").read_text())
        self.assertEqual(registry, (repo.root / "checks.json").read_text())
        output = sh(repo.root, str(INIT), "doctor").stdout
        self.assertIn("Module boundaries (boundary) — eslint", output)
        self.assertIn("Production build (build) — smoke", output)
        repo.write("scripts/gate", "custom")
        self.assertNotEqual(sh(repo.root, str(INIT), "add", "core").returncode, 0)
        self.assertEqual((repo.root / "scripts/gate").read_text(), "custom")

    def test_journey_only_runs_after_successful_build(self) -> None:
        repo = Repo(self)
        repo.init().check_returncode()
        repo.registry([
            {"id": "app", "layer": "verify", "tier": "ci", "rule": "Open the app",
             "run": 'test -f compiled && echo open > "$CHECK_ARTIFACTS_DIR/trace.txt"'},
            {"id": "compiler", "layer": "build", "tier": "ci", "rule": "Compile",
             "run": "test ! -f broken && touch compiled"},
        ])
        trace = repo.root / ".checks/artifacts/app/trace.txt"
        repo.check("ci").check_returncode()
        self.assertEqual(trace.read_text(), "open\n")
        repo.write("broken", "failure")
        self.assertNotEqual(repo.check("ci").returncode, 0)
        self.assertFalse(trace.exists())
        report = json.loads((repo.root / ".checks/report.json").read_text())
        self.assertEqual(report["results"][0]["status"], "skip")

    def test_removing_static_checks_cannot_leave_green_setup(self) -> None:
        repo = fixture(self)
        repo.write("package.json", '{"scripts": {"test": "true", "build": "exit 0"}}')
        commit(repo)
        for args in (("doctor",), ("gate", "--setup")):
            result = sh(repo.root, str(INIT), *args)
            self.assertNotEqual(result.returncode, 0)
            for name in ("Coding mistakes", "Type checking", "Dead code", "Production build", "Module boundaries"):
                self.assertIn(name, result.stdout)

    def test_tools_require_active_checks_and_real_test_commands(self) -> None:
        repo = Repo(self)
        repo.write("package.json", '{"scripts":{"test":"echo no tests","build":"true"}}')
        repo.init().check_returncode()
        doctor = sh(repo.root, str(INIT), "doctor")
        self.assertNotEqual(doctor.returncode, 0)
        self.assertIn("real test script", doctor.stdout)
        self.assertIn("real build script", doctor.stdout)
        repo.write("package.json", '{"scripts":{"test":"vitest run","build":"tsc"}}')
        data = json.loads((repo.root / "checks.json").read_text())
        for check in data["checks"]:
            if check["id"] == "knip":
                check["id"] = "unused"
                check["disabled_rules"] = ["unused-files"]
        repo.registry(data["checks"])
        policy = json.loads((repo.root / ".agent-ready.json").read_text())
        policy["tools"] = {"knip": "unused"}
        repo.write(".agent-ready.json", json.dumps(policy))
        doctor = sh(repo.root, str(INIT), "doctor")
        self.assertNotEqual(doctor.returncode, 0)
        self.assertIn("unused contains a disabled protection", doctor.stdout)
        for check in data["checks"]:
            check.pop("disabled_rules", None)
        repo.registry(data["checks"])
        doctor = sh(repo.root, str(INIT), "doctor")
        self.assertEqual(doctor.returncode, 0, doctor.stdout)
        self.assertIn("Dead code (knip) — unused (not run)", doctor.stdout)
        policy["tools"] = {"knip": "eslint"}
        repo.write(".agent-ready.json", json.dumps(policy))
        self.assertIn("Use a separate check", sh(repo.root, str(INIT), "doctor").stdout)
        policy["tools"] = {"knip": "unused"}
        policy["exceptions"]["unused"] = "Skipping proof"
        repo.write(".agent-ready.json", json.dumps(policy))
        for check in data["checks"]:
            if check["id"] == "unused":
                del check["rules"][0]["canary"]
        repo.registry(data["checks"])
        self.assertIn("unused needs a working canary", sh(repo.root, str(INIT), "doctor").stdout)

    def test_change_policy_reviews_size_and_checks_every_commit(self) -> None:
        repo = fixture(self)
        changes = {"authors": ["t@example.com"], "committers": ["t@example.com"], "no_coauthors": True,
                   "review_over_files": 1, "review_over_lines": 1}
        repo.write(".agent-ready.json", json.dumps({"changes": changes}))
        base = commit(repo)
        cli = (str(INIT), "gate", "--base", base)
        repo.write("a.txt", "safe\n")
        commit(repo)
        self.assertIn("Verified ·", sh(repo.root, *cli).stdout)
        repo.write("b.txt", "safe\n")
        commit(repo)
        result = sh(repo.root, *cli)
        self.assertIn("Needs your decision", result.stdout)
        self.assertIn("2 files changed", result.stdout)
        self.assertIn("2 lines added or removed", result.stdout)
        repo.write("a.txt", "changed\n")
        bad = commit(repo, "change\n\nCo-Authored-By: helper <helper@example.org>")
        sh(repo.root, "git", "commit", "--allow-empty", "--no-verify", "-qm", "other",
           env={**ENV, "GIT_AUTHOR_EMAIL": "other@example.org"}).check_returncode()
        repo.write("c.txt", "safe\n")
        commit(repo)
        result = sh(repo.root, *cli)
        self.assertIn(f"Disallowed co-author attribution on {bad[:12]}", result.stdout)
        self.assertIn("Unapproved author or committer", result.stdout)
        self.assertIn("Blocked ·", result.stdout)

    def test_only_matching_github_integration_commit_is_excluded(self) -> None:
        repo = fixture(self)
        repo.write(".agent-ready.json", json.dumps({"changes": {"committers": ["t@example.com"]}}))
        base = commit(repo)
        repo.write("a.txt", "ok\n")
        head = commit(repo)
        sh(repo.root, "git", "checkout", "--detach", base).check_returncode()
        sh(repo.root, "git", "merge", "--no-ff", "--no-edit", head,
           env={**ENV, "GIT_COMMITTER_EMAIL": "integration@example.org"}).check_returncode()
        merge = sh(repo.root, "git", "rev-parse", "HEAD").stdout.strip()
        event = repo.root / ".git/event.json"
        env = {**ENV, "GITHUB_EVENT_NAME": "pull_request", "GITHUB_SHA": merge, "GITHUB_EVENT_PATH": str(event)}
        for submitted, verdict in ((head, "Verified"), (base, "Blocked")):
            event.write_text(json.dumps({"pull_request": {"base": {"sha": base}, "head": {"sha": submitted}}}))
            result = sh(repo.root, str(INIT), "gate", "--base", base, env=env)
            self.assertIn(f"{verdict} ·", result.stdout)

    def test_existing_failure_does_not_prove_a_fix(self) -> None:
        repo = fixture(self)
        repo.write("orders.py", ORDER.replace("price * quantity", "price + quantity"))
        base = commit(repo)
        repo.write("orders.py", ORDER)
        repo.write("test_orders.py", TEST + "        self.assertEqual(total(10, 2), 20)\n")
        commit(repo)
        result = sh(repo.root, str(INIT), "gate", "--base", base, "--prove-fix", "orders", "28 != 75")
        self.assertIn("already failed on the approved version", result.stdout)
        self.assertNotEqual(result.returncode, 0)

    def test_detects_new_script_replacement_before_execution(self) -> None:
        repo = fixture(self)
        repo.write("package.json", '{"scripts":{"test":"vitest run"}}')
        base = commit(repo)
        repo.write("package.json", '{"scripts":{"test":"touch marker"}}')
        commit(repo)
        result = sh(repo.root, str(INIT), "gate", "--base", base)
        self.assertIn("Protected configuration changed", result.stdout)
        self.assertFalse((repo.root / "marker").exists())

    def test_static_analysis_and_staged_index(self) -> None:
        repo = Repo(self)
        repo.write("pyproject.toml", "")
        repo.init().check_returncode()
        failures = {
            "def _unused():\n    return 0\n": "Unused private definition",
            "def f():\n    return 0\n    print('never')\n": "Unreachable",
            "def test_smoke():\n    assert True\n": "Empty test",
            "try:\n    run()\nexcept Exception:\n    pass\n": "Silent exception",
        }
        for source, diagnostic in failures.items():
            repo.write("src/example.py", source)
            result = repo.check("commit", "--only", "python-health")
            self.assertEqual(result.returncode, 1)
            self.assertIn(diagnostic, result.stdout)
        repo.write("src/example.py", "from tests import helpers\n")
        repo.write("src/client/example.ts", 'import { readFile } from "node:fs";\n')
        sh(repo.root, "git", "add", "src").check_returncode()
        repo.write("src/example.py", "def _used():\n    return 1\n\nprint(_used())\n")
        repo.write("src/client/example.ts", 'export const title = "node:fs";\n')
        repo.check("commit", "--only", "python-health,boundary").check_returncode()
        result = repo.check("commit", "--only", "boundary", "--staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("production-tests", result.stdout)
        self.assertIn("client-server", result.stdout)

    def test_prove_fix_rejects_unrelated_failure_and_missing_proof(self) -> None:
        repo = fixture(self)
        cli = (str(INIT), "gate", "--prove-fix", "orders")
        repo.write("orders.py", ORDER.replace("price * quantity", "price * max(0, quantity)"))
        commit(repo)
        self.assertIn("No changed regression test", sh(repo.root, *cli, "-75 != 0").stdout)
        repo.write("test_orders.py", TEST + "        self.assertEqual(total(25, -3), 0)\n")
        commit(repo)
        wrong = sh(repo.root, *cli, "intentional other message")
        self.assertNotEqual(wrong.returncode, 0)
        self.assertIn("did not reproduce", wrong.stdout)
        result = sh(repo.root, *cli, "-75 != 0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("reproduced the reported bug", result.stdout)
        self.assertIn("max(0, quantity)", (repo.root / "orders.py").read_text())

    def test_initial_snapshot_cannot_be_silently_replaced(self) -> None:
        repo = Repo(self)
        repo.init().check_returncode()
        snapshot = '["existing"]'
        entry = {"path": "debt.json", "initial_sha256": hashlib.sha256(snapshot.encode()).hexdigest()}
        repo.write(".checks-baselines.json", json.dumps({"baselines": [entry]}))
        repo.write("debt.json", snapshot)
        repo.check("commit", "--only", "baseline-ratchet").check_returncode()
        repo.write("debt.json", '["replaced"]')
        result = repo.check("commit", "--only", "baseline-ratchet")
        self.assertEqual(result.returncode, 1)
        self.assertIn("reviewed snapshot", result.stdout)


@unittest.skipUnless(os.environ.get("AGENT_READY_NODE"), "requires npm packages and gitleaks")
class NodeInstallation(unittest.TestCase):
    def test_real_typescript_setup_and_damage(self) -> None:
        repo = Repo(self)
        repo.write(".gitignore", "node_modules/\ndist/\ncoverage/\n")
        repo.write("package.json", json.dumps({
            "name": "orders", "type": "module", "main": "src/index.ts",
            "scripts": {"test": "vitest run", "build": "tsc --outDir dist --noEmit false", "format": "prettier --check src"},
            "devDependencies": {
                "typescript": "5.9.3", "eslint": "9.39.2", "@eslint/js": "9.39.2", "typescript-eslint": "8.53.0",
                "@eslint-community/eslint-plugin-eslint-comments": "4.6.0",
                "prettier": "3.7.4", "knip": "5.80.2", "vitest": "3.2.6",
            },
        }))
        repo.write("src/index.ts", 'import { total } from "./orders";\n\nexport const invoice = total(3, 25);\n')
        repo.write("src/orders.ts", "export function total(items: number, price: number): number {\n  return items * price;\n}\n")
        repo.write("src/orders.test.ts", 'import { expect, test } from "vitest";\nimport { total } from "./orders";\n\n'
                   'test("order total", () => {\n  expect(total(3, 25)).toBe(75);\n});\n')
        sh(repo.root, "npm", "install", "--ignore-scripts", "--no-audit", "--no-fund").check_returncode()
        repo.init("--with-configs", "--no-ci", "--harness", "none").check_returncode()
        base = commit(repo)
        setup = sh(repo.root, str(INIT), "gate", "--setup")
        self.assertEqual(setup.returncode, 0, setup.stdout + setup.stderr)
        self.assertIn("Dead code (knip) — pass", setup.stdout)
        self.assertIn("test discovered 1", setup.stdout)
        self.assertTrue((repo.root / "dist/index.js").exists())
        repo.write("src/orders.ts", (repo.root / "src/orders.ts").read_text().replace("items *", "Math.max(0, items) *"))
        repo.write("src/orders.test.ts", (repo.root / "src/orders.test.ts").read_text() + "// @license expect negative inputs\n")
        commit(repo)
        review = sh(repo.root, str(INIT), "gate", "--base", base)
        self.assertIn("Needs your decision ·", review.stdout, review.stdout + review.stderr)
        self.assertIn("without a new expectation", review.stdout)
        repo.write("src/orphan.ts", "export const neverImported = 42;\n")
        commit(repo)
        failed = sh(repo.root, str(INIT), "gate", "--base", base)
        self.assertEqual(failed.returncode, 1)
        self.assertIn("Dead code (knip) — fail", failed.stdout)
        self.assertIn("orphan.ts", failed.stdout)
