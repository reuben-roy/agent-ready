from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
INIT = SKILL / "bin" / "agent-ready"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
ENV.pop("CI", None)
ENV.pop("CHECK_BASE", None)


def sh(cwd: Path, *args: str, input_: str | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, input=input_, env=env or ENV, check=False)


class Repo:
    def __init__(self, case: unittest.TestCase) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        case.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        sh(self.root, "git", "init", "-q", "-b", "main")
        (self.root / "README.md").write_text("fixture\n")
        sh(self.root, "git", "add", ".")
        sh(self.root, "git", "commit", "-qm", "seed")

    def init(self) -> subprocess.CompletedProcess[str]:
        return sh(self.root, str(INIT), "init", "--offline")

    def registry(self, checks: list[dict[str, object]]) -> None:
        def shaped(check: dict[str, object]) -> dict[str, object]:
            if "rules" in check:
                return check
            rule = {k: check[k] for k in ("rule", "layer", "canary") if k in check}
            rest = {k: v for k, v in check.items() if k not in rule}
            return {**rest, "rules": [rule]}
        (self.root / "checks.json").write_text(json.dumps({"checks": [shaped(c) for c in checks]}))

    def check(self, *args: str) -> subprocess.CompletedProcess[str]:
        return sh(self.root, str(self.root / "scripts" / "check"), *args)

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def comments_only(repo: Repo) -> None:
    repo.registry([{"id": "no-new-comments", "layer": "lint", "tier": "commit", "rule": "r",
                    "run": "scripts/checks/no-new-comments",
                    "canary": {"path": "__canary__.js", "content": "// narrates\nexport const c = 1;\n",
                               "expect": "new comment"}}])


class InitTest(unittest.TestCase):
    def test_init_is_idempotent_and_keeps_owned_files(self) -> None:
        repo = Repo(self)
        self.assertEqual(repo.init().returncode, 0)
        registry = (repo.root / "checks.json").read_text()
        settings = (repo.root / ".claude" / "settings.json").read_text()
        self.assertEqual(repo.init().returncode, 0)
        self.assertEqual((repo.root / "checks.json").read_text(), registry)
        self.assertEqual((repo.root / ".claude" / "settings.json").read_text(), settings)
        self.assertEqual((repo.root / "AGENTS.md").read_text().count("agent-ready:begin"), 1)
        self.assertEqual(sh(repo.root, "git", "config", "core.hooksPath").stdout.strip(), ".githooks")
        self.assertTrue(os.access(repo.root / "scripts" / "check", os.X_OK))

    def test_detects_python_and_node(self) -> None:
        repo = Repo(self)
        repo.write("pyproject.toml", "[project]\nname='x'\nversion='0'\n")
        repo.write("package.json", "{}")
        out = repo.init().stdout
        self.assertIn("stacks: node, python", out)
        ids = {c["id"] for c in json.loads((repo.root / "checks.json").read_text())["checks"]}
        self.assertTrue({"ruff", "basedpyright", "tsc", "eslint", "no-new-comments", "no-unsolicited-markdown"} <= ids)
        agents = (repo.root / "AGENTS.md").read_text()
        self.assertIn("When you fix a bug or take a correction", agents)
        self.assertIn("Climb the determinism pyramid", agents)

    def test_detects_go_rust_and_other_manifest_notes(self) -> None:
        repo = Repo(self)
        repo.write("go.mod", "module example.com/app\n\ngo 1.23\n")
        repo.write("Cargo.toml", '[package]\nname = "app"\nversion = "0.1.0"\n')
        repo.write("pom.xml", "<project></project>\n")
        out = repo.init().stdout
        self.assertIn("stacks: go, rust", out)
        self.assertIn("Maven project detected", out)
        ids = {c["id"] for c in json.loads((repo.root / "checks.json").read_text())["checks"]}
        self.assertTrue({"gofmt", "golangci-lint", "go-test", "rustfmt", "clippy", "cargo-test"} <= ids)
        workflow = (repo.root / ".github" / "workflows" / "checks.yml").read_text()
        self.assertIn("actions/setup-go", workflow)
        self.assertIn("Swatinem/rust-cache", workflow)
        dependabot = (repo.root / ".github" / "dependabot.yml").read_text()
        self.assertIn("gomod", dependabot)
        self.assertIn("cargo", dependabot)

    def test_swift_adds_macos_job(self) -> None:
        repo = Repo(self)
        repo.write("Package.swift", "// swift-tools-version:5.9\n")
        repo.init()
        workflow = (repo.root / ".github" / "workflows" / "checks.yml").read_text()
        self.assertIn("checks-macos", workflow)
        self.assertIn("--platform-only", workflow)


class RunnerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        self.repo.init()

    def test_rejects_invalid_registry_with_allowed_values(self) -> None:
        self.repo.registry([{"id": "x", "layer": "style", "tier": "commit", "rule": "r", "run": "true"}])
        out = self.repo.check()
        self.assertEqual(out.returncode, 2)
        self.assertIn("use one of boundary", out.stderr)

    def test_tiers_are_cumulative(self) -> None:
        self.repo.registry([
            {"id": "a", "layer": "lint", "tier": "commit", "rule": "r", "run": "true"},
            {"id": "b", "layer": "test", "tier": "push", "rule": "r", "run": "true"},
            {"id": "c", "layer": "test", "tier": "ci", "rule": "r", "run": "true"},
        ])
        self.assertIn("commit tier: 1 checks", self.repo.check("commit").stdout)
        self.assertIn("push tier: 2 checks", self.repo.check("push").stdout)
        self.assertIn("ci tier: 3 checks", self.repo.check("ci").stdout)

    def test_failure_prints_fix_and_writes_report(self) -> None:
        self.repo.registry([{"id": "bad", "layer": "lint", "tier": "commit", "rule": "r", "run": "echo boom; exit 1",
                             "fix": "make it pass"}])
        out = self.repo.check("commit")
        self.assertEqual(out.returncode, 1)
        self.assertIn("fix: make it pass", out.stdout)
        report = json.loads((self.repo.root / ".checks" / "report.json").read_text())
        self.assertEqual(report["rows"][0]["status"], "fail")
        page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("1 of 1 checks failed", page)
        self.assertIn("<div class='tree'>", page)
        self.assertIn("mark fail", page)
        self.assertEqual(sh(self.repo.root, "git", "status", "--porcelain", ".checks").stdout, "")

    def test_one_check_enforces_rules_in_several_layers(self) -> None:
        self.repo.registry([{"id": "grep", "tier": "commit", "run": "! grep -rqE 'BAD|IMPORT_FS' --include=*.txt .",
                             "rules": [
                                 {"rule": "No BAD markers.", "layer": "lint",
                                  "canary": {"path": "a.txt", "content": "BAD\n", "expect": ""}},
                                 {"rule": "src never touches the filesystem.", "layer": "boundary",
                                  "canary": {"path": "b.txt", "content": "IMPORT_FS\n", "expect": ""}},
                             ]}])
        self.assertEqual(self.repo.check("--canary").returncode, 0)
        out = self.repo.check("commit")
        self.assertIn("commit tier: 1 checks", out.stdout)
        page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("All 1 checks passed", page)
        self.assertIn("src never touches the filesystem.", page)
        self.assertEqual(page.count("canary proven"), 2)
        listed = self.repo.check("--list").stdout
        self.assertIn("boundary", listed)
        self.assertIn("grep", listed)

    def test_rejects_a_check_without_rules(self) -> None:
        (self.repo.root / "checks.json").write_text(json.dumps({"checks": [{"id": "x", "tier": "commit", "run": "true"}]}))
        out = self.repo.check()
        self.assertEqual(out.returncode, 2)
        self.assertIn("'rules' must list at least one rule", out.stderr)

    def test_timeout_kills_the_process_group(self) -> None:
        self.repo.registry([{"id": "slow", "layer": "test", "tier": "commit", "rule": "r", "run": "sleep 30 | cat",
                             "timeout": 1}])
        out = self.repo.check("commit")
        self.assertEqual(out.returncode, 1)
        self.assertIn("timed out after 1s", out.stdout)

    def test_other_platform_checks_are_skipped_visibly(self) -> None:
        other = "linux" if os.uname().sysname == "Darwin" else "macos"
        self.repo.registry([{"id": "elsewhere", "layer": "test", "tier": "commit", "rule": "r", "run": "false",
                             "platform": other}])
        out = self.repo.check("commit")
        self.assertEqual(out.returncode, 0)
        self.assertIn("1 skipped", out.stdout)

    def test_canary_proves_and_catches_a_toothless_check(self) -> None:
        self.repo.registry([
            {"id": "bites", "layer": "lint", "tier": "commit", "rule": "r", "run": "! grep -rq BAD --include=*.txt .",
             "canary": {"path": "sub/dir/canary.txt", "content": "BAD\n", "expect": ""}},
            {"id": "toothless", "layer": "lint", "tier": "commit", "rule": "r", "run": "true",
             "canary": {"path": "canary.txt", "content": "BAD\n", "expect": ""}},
        ])
        out = self.repo.check("--canary")
        self.assertEqual(out.returncode, 1)
        self.assertIn("✓ bites", out.stdout)
        self.assertIn("✗ toothless", out.stdout)
        self.assertIn("stayed green", out.stdout)
        self.assertFalse((self.repo.root / "sub").exists())
        self.repo.check("commit")
        page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("canary proven", page)
        self.assertIn("canary broken", page)

    def test_report_updates_while_checks_are_running(self) -> None:
        self.repo.registry([
            {"id": "fast", "layer": "lint", "tier": "commit", "rule": "fast", "run": "true"},
            {"id": "slow", "layer": "test", "tier": "commit", "rule": "slow", "run": "sleep 0.6"},
        ])
        proc = subprocess.Popen(
            [str(self.repo.root / "scripts" / "check"), "commit"],
            cwd=self.repo.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=ENV,
        )
        saw_running = False
        deadline = time.monotonic() + 5.0
        report_json = self.repo.root / ".checks" / "report.json"
        while time.monotonic() < deadline and proc.poll() is None:
            if report_json.is_file():
                try:
                    data = json.loads(report_json.read_text())
                    if data.get("running") is True:
                        saw_running = True
                        break
                except json.JSONDecodeError:
                    pass
            time.sleep(0.05)
        proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 0)
        self.assertTrue(saw_running)
        final_page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("data-running='0'", final_page)

    def test_severity_classification_and_rule_toggling(self) -> None:
        ruff_warn = json.dumps([{
            "code": "E501", "filename": "a.py", "location": {"row": 1, "column": 1}, "message": "Line too long",
        }])
        ruff_crit = json.dumps([
            {"code": "E501", "filename": "a.py", "location": {"row": 1, "column": 1}, "message": "Line too long"},
            {"code": "S307", "filename": "a.py", "location": {"row": 2, "column": 1}, "message": "Use of eval"},
        ])
        self.repo.write("warn.json", ruff_warn)
        self.repo.write("crit.json", ruff_crit)
        self.repo.registry([
            {"id": "lint-warn", "layer": "lint", "tier": "commit", "rule": "warnings only", "run": "cat warn.json; exit 1"},
            {"id": "lint-crit", "layer": "security", "tier": "commit", "rule": "no eval", "run": "cat crit.json; exit 1"},
        ])
        out = self.repo.check("commit")
        self.assertEqual(out.returncode, 1)
        report = json.loads((self.repo.root / ".checks" / "report.json").read_text())
        by_id = {entry["id"]: entry for entry in report["results"]}
        self.assertEqual(by_id["lint-warn"]["status"], "pass")
        self.assertEqual(by_id["lint-crit"]["status"], "fail")
        page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("1 critical", page)
        self.assertIn("2 warning", page)

        self.assertEqual(self.repo.check("--disable", "lint-crit:S307").returncode, 0)
        after = self.repo.check("commit")
        self.assertEqual(after.returncode, 0)
        self.assertEqual(self.repo.check("--disable", "lint-warn").returncode, 0)
        off_run = self.repo.check("commit")
        self.assertEqual(off_run.returncode, 0)
        off_page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("mark disabled", off_page)
        self.assertEqual(self.repo.check("--enable", "lint-warn").returncode, 0)
        self.assertEqual(self.repo.check("--enable", "lint-crit:S307").returncode, 0)
        self.assertEqual(self.repo.check("commit").returncode, 1)

    def test_formal_layer_and_artifact_rendering(self) -> None:
        self.repo.write("extra/clip.mp4", "mp4")
        self.repo.registry([{
            "id": "tlc-spec",
            "layer": "formal",
            "tier": "ci",
            "rule": "State machine model holds.",
            "run": (
                "mkdir -p \"$CHECK_ARTIFACTS_DIR\" && "
                "printf 'stateDiagram-v2\\n  Idle --> Done\\n' > \"$CHECK_ARTIFACTS_DIR/flow.mmd\" && "
                "printf 'png' > \"$CHECK_ARTIFACTS_DIR/proof.png\""
            ),
            "artifacts": ["extra/*.mp4"],
        }])
        out = self.repo.check("ci")
        self.assertEqual(out.returncode, 0)
        report = json.loads((self.repo.root / ".checks" / "report.json").read_text())
        artifacts = report["results"][0]["artifacts"]
        self.assertEqual(
            artifacts,
            [".checks/artifacts/tlc-spec/flow.mmd", ".checks/artifacts/tlc-spec/proof.png", "extra/clip.mp4"],
        )
        page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("Verification Artifacts", page)
        self.assertIn("artifacts/tlc-spec/proof.png", page)
        self.assertIn("stateDiagram-v2", page)
        self.assertIn("../extra/clip.mp4", page)


class CommentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        self.repo.init()
        comments_only(self.repo)
        sh(self.repo.root, "git", "add", ".")
        sh(self.repo.root, "git", "commit", "-qm", "kit")

    def run_on(self, rel: str, text: str) -> subprocess.CompletedProcess[str]:
        self.repo.write(rel, text)
        return self.repo.check("commit")

    def test_flags_narration_in_new_and_changed_files(self) -> None:
        self.assertEqual(self.run_on("a.ts", "// set up the thing\nexport const a = 1;\n").returncode, 1)
        self.assertEqual(self.run_on("a.ts", "export const a = 1;\n").returncode, 0)
        out = self.run_on("b.py", "x = 1  # the x\n")
        self.assertEqual(out.returncode, 1)
        self.assertIn("b.py:1: new comment", out.stdout)

    def test_allows_directives_urls_shebangs_and_strings(self) -> None:
        source = (
            "#!/usr/bin/env python3\n"
            "import os  # noqa: F401\n"
            'URL = "http://x # not a comment"\n'
            "# Safari drops the event: https://bugs.webkit.org/show_bug.cgi?id=1\n"
            "# second line of the same cited block\n"
        )
        self.assertEqual(self.run_on("c.py", source).returncode, 0)
        directive = "// eslint-disable-next-line no-console -- CLI output\nconsole.log(1);\n"
        self.assertEqual(self.run_on("d.ts", directive).returncode, 0)

    def test_ignores_vendored_paths_and_legacy_comments(self) -> None:
        self.repo.write(".gitattributes", "vendor/** linguist-vendored\n")
        self.assertEqual(self.run_on("vendor/lib.js", "// upstream\n").returncode, 0)
        self.repo.write("legacy.js", "// old\nexport const a = 1;\n")
        sh(self.repo.root, "git", "add", ".")
        sh(self.repo.root, "git", "commit", "-qm", "legacy", "--no-verify")
        self.assertEqual(self.run_on("legacy.js", "// old\nexport const a = 2;\n").returncode, 0)

    def test_pre_commit_hook_rejects_staged_comment(self) -> None:
        self.repo.write("e.js", "// explains\nexport const e = 1;\n")
        sh(self.repo.root, "git", "add", "e.js")
        rejected = sh(self.repo.root, "git", "commit", "-qm", "e")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("carry its meaning in a name", rejected.stdout + rejected.stderr)
        self.repo.write("e.js", "export const e = 1;\n")
        sh(self.repo.root, "git", "add", "e.js")
        self.assertEqual(sh(self.repo.root, "git", "commit", "-qm", "e").returncode, 0)


class AgentHookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        self.repo.init()

    def guard(self, command: str) -> int:
        payload = json.dumps({"tool_input": {"command": command}})
        return sh(self.repo.root, str(self.repo.root / ".claude" / "hooks" / "guard-git"), input_=payload).returncode

    def test_guard_blocks_bypasses_and_discards(self) -> None:
        for command in (
            "git commit --no-verify -m x", "git commit -nm x", "git add . && git commit -n -m x",
            "git -c core.hooksPath=/dev/null commit -m x", "git config core.hooksPath .husky",
            "git push --force origin main", "git push -f", "git push origin +main", "git reset --hard HEAD~1",
            "git clean -fd", "git branch -D topic", "git checkout -- .", "git restore .",
            "FOO=1 git commit --no-verify",
        ):
            self.assertEqual(self.guard(command), 2, command)

    def test_guard_allows_normal_work(self) -> None:
        for command in (
            "git commit -m 'fix -n handling'", "git push --force-with-lease origin topic", "git push -u origin topic",
            "git restore --staged .", "git config --get core.hooksPath", "git status", "echo git reset --hard",
            "git log -n 5",
        ):
            self.assertEqual(self.guard(command), 0, command)

    def test_turn_hook_runs_only_when_the_turn_changed_files(self) -> None:
        turn = str(self.repo.root / ".claude" / "hooks" / "turn")
        env = {**ENV, "CLAUDE_PROJECT_DIR": str(self.repo.root)}
        self.repo.registry([{"id": "no-bad", "layer": "lint", "tier": "commit", "rule": "r",
                             "run": "! grep -rq BAD --include=*.txt ."}])
        sh(self.repo.root, "git", "add", ".")
        sh(self.repo.root, "git", "commit", "-qm", "kit", "--no-verify")
        sh(self.repo.root, turn, "start", input_="{}", env=env)
        self.assertEqual(sh(self.repo.root, turn, "stop", input_="{}", env=env).returncode, 0)
        self.repo.write("x.txt", "BAD\n")
        blocked = sh(self.repo.root, turn, "stop", input_="{}", env=env)
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("no-bad", blocked.stderr)
        self.repo.write("x.txt", "good\n")
        self.assertEqual(sh(self.repo.root, turn, "stop", input_="{}", env=env).returncode, 0)

    def test_turn_hook_blocks_once_per_change_and_at_most_three_times(self) -> None:
        turn = str(self.repo.root / ".claude" / "hooks" / "turn")
        env = {**ENV, "CLAUDE_PROJECT_DIR": str(self.repo.root)}
        self.repo.registry([{"id": "red", "layer": "lint", "tier": "commit", "rule": "r", "run": "false"}])
        sh(self.repo.root, turn, "start", input_="{}", env=env)

        def stop_after(content: str | None) -> int:
            if content is not None:
                self.repo.write("y.txt", content)
            return sh(self.repo.root, turn, "stop", input_="{}", env=env).returncode

        self.assertEqual([stop_after("a\n"), stop_after(None)], [2, 0])
        self.assertEqual([stop_after("b\n"), stop_after("c\n"), stop_after("d\n")], [2, 2, 0])


class MarkdownGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        self.repo.init()
        self.repo.registry([{
            "id": "no-unsolicited-markdown",
            "layer": "lint",
            "tier": "commit",
            "rule": "No unsolicited markdown files.",
            "run": "scripts/checks/no-unsolicited-markdown",
            "canary": {"path": "__canary_notes__.md", "content": "# scratch\n", "expect": "unsolicited markdown"},
        }])
        sh(self.repo.root, "git", "add", ".")
        sh(self.repo.root, "git", "commit", "-qm", "kit", "--no-verify")

    def test_canary_and_allowlist_rules(self) -> None:
        self.assertEqual(self.repo.check("--canary").returncode, 0)
        self.repo.write("docs/design.md", "# design\n")
        self.repo.write(".claude/notes.md", "# hook note\n")
        self.assertEqual(self.repo.check("commit").returncode, 0)

        self.repo.write("NOTES.md", "# ad-hoc note\n")
        blocked = self.repo.check("commit")
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("NOTES.md: unsolicited markdown file", blocked.stdout)

        self.repo.write(".checks-md-allowlist", "NOTES.md\n")
        self.assertEqual(self.repo.check("commit").returncode, 0)

    def test_pre_commit_rejects_staged_unsolicited_markdown(self) -> None:
        self.repo.write("SCRATCH.md", "# temporary\n")
        sh(self.repo.root, "git", "add", "SCRATCH.md")
        rejected = sh(self.repo.root, "git", "commit", "-qm", "scratch")
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("unsolicited markdown", rejected.stdout + rejected.stderr)
        sh(self.repo.root, "git", "reset", "-q", "HEAD", "SCRATCH.md")
        (self.repo.root / "SCRATCH.md").unlink()
        self.repo.write("docs/architecture.md", "# architecture\n")
        sh(self.repo.root, "git", "add", "docs/architecture.md")
        self.assertEqual(sh(self.repo.root, "git", "commit", "-qm", "docs").returncode, 0)


if __name__ == "__main__":
    unittest.main()
