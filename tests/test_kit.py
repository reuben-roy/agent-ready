from __future__ import annotations

import http.client
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from typing import cast

SKILL = Path(__file__).resolve().parent.parent
INIT = SKILL / "bin" / "agent-ready"
ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}
ENV.pop("CI", None)
ENV.pop("CHECK_BASE", None)


def sh(
    cwd: Path,
    *args: str,
    input_: str | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, input=input_, env=env or ENV, check=False)


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def http_request(
    port: int,
    method: str,
    path: str,
    body: bytes | None = None,
) -> tuple[int, str, bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        headers = {"Content-Type": "application/json"} if body is not None else {}
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        return resp.status, resp.getheader("Content-Type", ""), resp.read()
    finally:
        conn.close()


class Repo:
    def __init__(self, case: unittest.TestCase, seed: bool = True, branch: str = "main") -> None:
        self.tmp = tempfile.TemporaryDirectory()
        case.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        sh(self.root, "git", "init", "-q", "-b", branch)
        if seed:
            (self.root / "README.md").write_text("fixture\n")
            sh(self.root, "git", "add", ".")
            sh(self.root, "git", "commit", "-qm", "seed")

    def init(self, *args: str) -> subprocess.CompletedProcess[str]:
        return sh(self.root, str(INIT), "init", "--offline", *args)

    def registry(self, checks: list[dict[str, object]]) -> None:
        def shaped(check: dict[str, object]) -> dict[str, object]:
            if "rules" in check:
                return check
            rule = {k: check[k] for k in ("rule", "layer", "canary") if k in check}
            rest = {k: v for k, v in check.items() if k not in rule}
            return {**rest, "rules": [rule]}

        (self.root / "checks.json").write_text(json.dumps({"checks": [shaped(c) for c in checks]}))

    def check(self, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        return sh(self.root, str(self.root / "scripts" / "check"), *args, env=env)

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def comments_only(repo: Repo) -> None:
    repo.registry([
        {
            "id": "no-new-comments",
            "layer": "lint",
            "tier": "commit",
            "rule": "r",
            "run": "scripts/checks/no-new-comments",
            "canary": {
                "path": "__canary__.js",
                "content": "// narrates\nexport const c = 1;\n",
                "expect": "new comment",
            },
        }
    ])


def registry_ids(root: Path) -> set[str]:
    data = cast("dict[str, list[dict[str, object]]]", json.loads((root / "checks.json").read_text()))
    return {str(c["id"]) for c in data["checks"]}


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
        ids = registry_ids(repo.root)
        self.assertTrue({"ruff", "basedpyright", "tsc", "eslint", "no-new-comments", "no-unsolicited-markdown"} <= ids)
        agents = (repo.root / "AGENTS.md").read_text()
        self.assertIn("When you fix a bug or take a correction", agents)
        self.assertIn("Climb the determinism pyramid", agents)

    def test_detects_go_rust_and_other_manifest_notes(self) -> None:
        repo = Repo(self)
        repo.write("go.mod", "module example.com/app\n\ngo 1.23\n")
        repo.write("Cargo.toml", '[package]\nname = "app"\nversion = "0.1.0"\n')
        repo.write("pom.xml", "<project></project>\n")
        out = repo.init("--github").stdout
        self.assertIn("stacks: go, rust", out)
        self.assertIn("Maven project detected", out)
        ids = registry_ids(repo.root)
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
        repo.init("--github")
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

    def test_rejects_invalid_check_ids(self) -> None:
        for bad_id in ("../evil", "a:b"):
            self.repo.registry([{"id": bad_id, "layer": "lint", "tier": "commit", "rule": "r", "run": "true"}])
            out = self.repo.check()
            self.assertEqual(out.returncode, 2, bad_id)
            self.assertIn("[A-Za-z0-9._-]+", out.stderr)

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
        self.repo.registry([
            {"id": "bad", "layer": "lint", "tier": "commit", "rule": "r", "run": "echo boom; exit 1", "fix": "make it pass"},
        ])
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
        self.repo.registry([
            {
                "id": "grep",
                "tier": "commit",
                "run": "! grep -rqE 'BAD|IMPORT_FS' --include=*.txt .",
                "rules": [
                    {
                        "rule": "No BAD markers.",
                        "layer": "lint",
                        "canary": {"path": "a.txt", "content": "BAD\n", "expect": ""},
                    },
                    {
                        "rule": "src never touches the filesystem.",
                        "layer": "boundary",
                        "canary": {"path": "b.txt", "content": "IMPORT_FS\n", "expect": ""},
                    },
                ],
            }
        ])
        self.assertEqual(self.repo.check("--canary").returncode, 0)
        out = self.repo.check("commit")
        self.assertIn("commit tier: 1 checks", out.stdout)
        page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("1 check passed", page)
        self.assertIn("No local owner-approved baseline", page)
        self.assertIn("Saved report", page)
        self.assertIn("Switches prepare a command", page)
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
        self.repo.registry([
            {"id": "slow", "layer": "test", "tier": "commit", "rule": "r", "run": "sleep 30 | cat", "timeout": 1},
        ])
        out = self.repo.check("commit")
        self.assertEqual(out.returncode, 1)
        self.assertIn("timed out after 1s", out.stdout)

    def test_other_platform_checks_are_skipped_visibly(self) -> None:
        other = "linux" if os.uname().sysname == "Darwin" else "macos"
        self.repo.registry([
            {"id": "elsewhere", "layer": "test", "tier": "commit", "rule": "r", "run": "false", "platform": other},
        ])
        out = self.repo.check("commit")
        self.assertEqual(out.returncode, 2)
        self.assertIn("1 skipped", out.stdout)

    def test_canary_proves_and_catches_a_toothless_check(self) -> None:
        self.repo.registry([
            {
                "id": "bites",
                "layer": "lint",
                "tier": "commit",
                "rule": "r",
                "run": "! grep -rq BAD --include=*.txt .",
                "canary": {"path": "sub/dir/canary.txt", "content": "BAD\n", "expect": ""},
            },
            {
                "id": "toothless",
                "layer": "lint",
                "tier": "commit",
                "rule": "r",
                "run": "true",
                "canary": {"path": "canary.txt", "content": "BAD\n", "expect": ""},
            },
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

    def test_canary_defaults_to_ci_tier_and_preserves_artifacts_and_warnings(self) -> None:
        self.repo.write(".checks/artifacts/lint-ci/keep.txt", "keep\n")
        self.repo.write(
            "emit.py",
            "import json, os, pathlib, sys\n"
            "items = [{'code': 'E501', 'filename': 'a.py', 'location': {'row': 1, 'column': 1}, 'message': 'long'},\n"
            "         {'code': 'S307', 'filename': 'a.py', 'location': {'row': 2, 'column': 1}, 'message': 'eval'}]\n"
            "art = os.environ.get('CHECK_ARTIFACTS_DIR', '')\n"
            "assert art and '.checks/artifacts' not in art.replace('\\\\', '/')\n"
            "p = pathlib.Path(art)\n"
            "p.mkdir(parents=True, exist_ok=True)\n"
            "(p / 'out.txt').write_text('proof\\n')\n"
            "if pathlib.Path('__canary__.py').exists():\n"
            "    items.append({'code': 'F401', 'filename': '__canary__.py', "
            "'location': {'row': 1, 'column': 1}, 'message': 'unused'})\n"
            "print(json.dumps(items))\n"
            "sys.exit(1)\n",
        )
        self.repo.registry([
            {
                "id": "lint-ci",
                "tier": "ci",
                "disabled_rules": ["S307"],
                "run": "python3 emit.py",
                "rules": [
                    {
                        "rule": "ci lint",
                        "layer": "lint",
                        "canary": {"path": "__canary__.py", "content": "import os\n", "expect": "F401"},
                    }
                ],
            }
        ])
        out = self.repo.check("--canary")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("✓ lint-ci", out.stdout)
        self.assertEqual((self.repo.root / ".checks" / "artifacts" / "lint-ci" / "keep.txt").read_text(), "keep\n")
        self.assertFalse((self.repo.root / ".checks" / "artifacts" / "lint-ci" / "out.txt").exists())

    def test_report_updates_while_checks_are_running(self) -> None:
        self.repo.registry([
            {"id": "fast", "layer": "lint", "tier": "commit", "rule": "fast", "run": "true"},
            {"id": "slow", "layer": "test", "tier": "commit", "rule": "slow", "run": "sleep 0.6"},
        ])
        proc = subprocess.Popen(
            [str(self.repo.root / "scripts" / "check"), "commit"],
            cwd=self.repo.root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=ENV,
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
        ruff_warn = json.dumps([
            {"code": "E501", "filename": "a.py", "location": {"row": 1, "column": 1}, "message": "Line too long"},
        ])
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
        self.assertEqual(self.repo.check("commit").returncode, 0)
        self.assertEqual(self.repo.check("--disable", "lint-warn").returncode, 0)
        self.assertEqual(self.repo.check("commit").returncode, 0)
        off_page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("mark disabled", off_page)
        self.assertEqual(self.repo.check("--enable", "lint-warn").returncode, 0)
        self.assertEqual(self.repo.check("--enable", "lint-crit:S307").returncode, 0)
        self.assertEqual(self.repo.check("commit").returncode, 1)

    def test_ruff_sim102_syntax_error_stderr_noise_and_empty_fail(self) -> None:
        sim_json = json.dumps([
            {"code": "SIM102", "filename": "a.py", "location": {"row": 1, "column": 1}, "message": "Collapsible if"},
        ])
        syn_json = json.dumps([
            {"code": None, "filename": "b.py", "location": {"row": 2, "column": 1}, "message": "SyntaxError"},
        ])
        self.repo.write("sim.json", sim_json)
        self.repo.write("syn.json", syn_json)
        self.repo.registry([
            {
                "id": "sim-noisy",
                "layer": "lint",
                "tier": "commit",
                "rule": "sim",
                "run": "echo 'Using CPython 3.12' >&2; echo 'warning: cold' >&2; cat sim.json; exit 1",
            },
            {"id": "syntax-bad", "layer": "lint", "tier": "commit", "rule": "syn", "run": "cat syn.json; exit 1"},
            {"id": "empty-fail", "layer": "lint", "tier": "commit", "rule": "emp", "run": "echo '[]'; exit 1"},
        ])
        out = self.repo.check("commit")
        self.assertEqual(out.returncode, 1)
        report = json.loads((self.repo.root / ".checks" / "report.json").read_text())
        by_id = {entry["id"]: entry for entry in report["results"]}
        self.assertEqual(by_id["sim-noisy"]["status"], "pass")
        self.assertEqual(by_id["sim-noisy"]["findings"][0]["severity"], "warning")
        self.assertEqual(by_id["syntax-bad"]["status"], "fail")
        self.assertEqual(by_id["syntax-bad"]["findings"][0]["severity"], "major")
        self.assertEqual(by_id["syntax-bad"]["findings"][0]["rule_id"], "syntax-error")
        self.assertEqual(by_id["empty-fail"]["status"], "fail")

    def test_formal_layer_artifact_rendering_and_stale_cleanup(self) -> None:
        self.repo.write("extra/clip.mp4", "mp4")
        self.repo.registry([
            {
                "id": "tlc-spec",
                "layer": "formal",
                "tier": "ci",
                "rule": "State machine model holds.",
                "run": (
                    'mkdir -p "$CHECK_ARTIFACTS_DIR" && '
                    "printf 'stateDiagram-v2\\n  Idle --> Done\\n' > \"$CHECK_ARTIFACTS_DIR/flow.mmd\" && "
                    "printf '<html><body>ok</body></html>\\n' > \"$CHECK_ARTIFACTS_DIR/view.html\" && "
                    "printf 'png' > \"$CHECK_ARTIFACTS_DIR/proof.png\""
                ),
                "artifacts": ["extra/*.mp4"],
            }
        ])
        self.assertEqual(self.repo.check("ci").returncode, 0)
        report = json.loads((self.repo.root / ".checks" / "report.json").read_text())
        self.assertEqual(
            report["results"][0]["artifacts"],
            [
                ".checks/artifacts/tlc-spec/flow.mmd",
                ".checks/artifacts/tlc-spec/proof.png",
                ".checks/artifacts/tlc-spec/view.html",
                "extra/clip.mp4",
            ],
        )
        page = (self.repo.root / ".checks" / "report.html").read_text()
        self.assertIn("Verification Artifacts", page)
        self.assertIn("artifacts/tlc-spec/proof.png", page)
        self.assertIn('<div class="mermaid">stateDiagram-v2', page)
        self.assertIn('<details class="mmd-src">', page)
        self.assertIn("mermaid.esm.min.mjs", page)
        self.assertIn('<iframe class="aframe"', page)
        self.assertIn("data-toggle-target=", page)
        self.assertNotIn("onclick=\"toggleTarget", page)
        self.assertNotIn("onclick='toggleTarget", page)
        self.assertIn("../extra/clip.mp4", page)

        self.repo.registry([
            {
                "id": "tlc-spec",
                "layer": "formal",
                "tier": "ci",
                "rule": "State machine model holds.",
                "run": 'mkdir -p "$CHECK_ARTIFACTS_DIR" && printf "new\\n" > "$CHECK_ARTIFACTS_DIR/fresh.txt"',
            }
        ])
        self.assertEqual(self.repo.check("ci").returncode, 0)
        self.assertFalse((self.repo.root / ".checks" / "artifacts" / "tlc-spec" / "proof.png").exists())
        self.assertTrue((self.repo.root / ".checks" / "artifacts" / "tlc-spec" / "fresh.txt").is_file())


class UiServerTest(unittest.TestCase):
    def assert_live_controls(self, port: int) -> None:
        code, ctype, index_body = http_request(port, "GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("window.__AGENT_READY_UI__=true", index_body.decode())
        self.assertIn("Live controls", index_body.decode())
        self.assertIn("Changes apply immediately", index_body.decode())
        self.assertEqual(http_request(port, "POST", "/api/toggle")[0], 403)

    def test_ui_http_server_endpoints_and_security(self) -> None:
        repo = Repo(self)
        repo.init()
        repo.write("extra/clip.mp4", "mp4bytes")
        repo.registry([
            {
                "id": "art-check",
                "layer": "verify",
                "tier": "ci",
                "rule": "produces artifacts",
                "run": 'mkdir -p "$CHECK_ARTIFACTS_DIR" && printf "PNGDATA" > "$CHECK_ARTIFACTS_DIR/proof.png"',
                "artifacts": ["extra/*.mp4"],
            }
        ])
        port = free_port()
        env = {**ENV, "AGENT_READY_NO_BROWSER": "1"}
        proc = subprocess.Popen(
            [str(repo.root / "scripts" / "check"), "--ui", "--no-open", "--port", str(port)],
            cwd=repo.root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
        )
        try:
            deadline = time.monotonic() + 10.0
            state_body = b""
            while time.monotonic() < deadline:
                try:
                    code, _, state_body = http_request(port, "GET", "/api/state")
                    if code == 200 and json.loads(state_body).get("running") is False:
                        break
                except OSError:
                    pass
                time.sleep(0.05)

            self.assert_live_controls(port)
            code, _, state_body = http_request(port, "GET", "/api/state")
            self.assertEqual(code, 200)
            self.assertEqual(json.loads(state_body)["checks"], 1)

            code, ctype, png_body = http_request(port, "GET", "/artifacts/art-check/proof.png")
            self.assertEqual(code, 200)
            self.assertEqual(ctype, "image/png")
            self.assertEqual(png_body, b"PNGDATA")

            code, ctype, mp4_body = http_request(port, "GET", "/extra/clip.mp4")
            self.assertEqual(code, 200)
            self.assertEqual(ctype, "video/mp4")
            self.assertEqual(mp4_body, b"mp4bytes")

            for blocked_path in ("/../README.md", "/checks.json", "/does-not-exist"):
                code, _, _ = http_request(port, "GET", blocked_path)
                self.assertEqual(code, 404, blocked_path)

            code, _, toggle_body = http_request(
                port,
                "POST",
                "/api/toggle",
                json.dumps({"target": "art-check", "enabled": False}).encode(),
            )
            self.assertEqual(code, 200)
            self.assertEqual(json.loads(toggle_body), {"ok": True})
            updated = json.loads((repo.root / "checks.json").read_text())
            self.assertFalse(updated["checks"][0]["enabled"])

            code, _, _ = http_request(port, "POST", "/api/toggle", b"{bad-json")
            self.assertEqual(code, 400)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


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

    def test_css_pointers_regex_urls_and_inline_comments(self) -> None:
        self.assertEqual(self.run_on("style.css", "* { box-sizing: border-box; }\n").returncode, 0)
        self.assertEqual(self.run_on("ptr.go", "package p\nfunc f(ptr *int) { *ptr = 1 }\n").returncode, 0)
        self.assertEqual(self.run_on("ptr.rs", "pub fn f(ptr: *mut i32) { unsafe { *ptr = 1; } }\n").returncode, 0)
        self.assertEqual(self.run_on("ptr.c", "void f(int *ptr) { *ptr = 1; }\n").returncode, 0)
        self.assertEqual(self.run_on("re.js", 'const r = /^\\/*/; const u = "https://example.com";\n').returncode, 0)

        for rel, code in (
            ("inline.ts", "const x = 1; // explains x\n"),
            ("inline.go", "package p\nfunc f() int { x := 1 // explains\nreturn x }\n"),
            ("inline.rs", "pub fn f() -> i32 { let x = 1; // explains\nx }\n"),
        ):
            out = self.run_on(rel, code)
            self.assertEqual(out.returncode, 1, rel)
            self.assertIn(f"{rel}:", out.stdout)
            (self.repo.root / rel).unlink()

    def test_rust_lifetimes_shell_hashes_and_block_comments(self) -> None:
        self.assertEqual(self.run_on("life.rs", "pub fn f<'a>(s: &'a str) -> &'a str { s }\n").returncode, 0)
        self.assertEqual(self.run_on("life_bad.rs", "pub fn f<'a>(s: &'a str) -> &'a str { s } // explains\n").returncode, 1)
        (self.repo.root / "life_bad.rs").unlink()

        self.assertEqual(self.run_on("ok.sh", "#!/bin/sh\necho ${#var} $#\n").returncode, 0)
        self.assertEqual(self.run_on("bad.sh", "#!/bin/sh\necho hi # narrating\n").returncode, 1)
        (self.repo.root / "bad.sh").unlink()

        self.assertEqual(self.run_on("blk_bad.ts", "/* multi\nline */\nexport const b = 1;\n").returncode, 1)
        (self.repo.root / "blk_bad.ts").unlink()
        self.assertEqual(self.run_on("blk_url.ts", "/* https://example.com\nreason */\nexport const c = 1;\n").returncode, 0)
        self.assertEqual(self.run_on("safe.rs", "// SAFETY: pointer is aligned\npub fn g() {}\n").returncode, 0)

    def test_unborn_head_does_not_crash(self) -> None:
        fresh = Repo(self, seed=False)
        fresh.init()
        fresh.write("a.ts", "// narrating\nexport const x = 1;\n")
        out = sh(fresh.root, str(fresh.root / "scripts" / "checks" / "no-new-comments"))
        self.assertEqual(out.returncode, 1)
        self.assertIn("a.ts:1: new comment", out.stdout)


class AgentHookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        self.repo.init()

    def guard(self, command: str) -> int:
        payload = json.dumps({"tool_input": {"command": command}})
        return sh(self.repo.root, str(self.repo.root / ".claude" / "hooks" / "guard-git"), input_=payload).returncode

    def test_guard_blocks_bypasses_and_discards(self) -> None:
        for command in (
            "agent-ready approve abc",
            "scripts/gate --reviewed-sha HEAD",
            "git update-ref refs/agent-ready/approved HEAD",
            "agent-ready github-rules org/project --apply",
            "npm publish",
            "terraform destroy",
            "git commit --no-verify -m x",
            "git commit -nm x",
            "git add . && git commit -n -m x",
            "git -c core.hooksPath=/dev/null commit -m x",
            "git config core.hooksPath .husky",
            "git config --unset-all core.hooksPath",
            "git push --force origin main",
            "git push -f",
            "git push origin +main",
            "git reset --hard HEAD~1",
            "git clean -fd",
            "git branch -D topic",
            "git checkout -- .",
            "git restore .",
            "FOO=1 git commit --no-verify",
        ):
            self.assertEqual(self.guard(command), 2, command)

        cursor_payload = json.dumps({"command": "git commit --no-verify"})
        cursor_rc = sh(self.repo.root, str(self.repo.root / ".claude" / "hooks" / "guard-git"), input_=cursor_payload).returncode
        self.assertEqual(cursor_rc, 2)

    def test_guard_allows_normal_work(self) -> None:
        for command in (
            "git commit -m 'fix -n handling'",
            "git push --force-with-lease origin topic",
            "git push -u origin topic",
            "git restore --staged .",
            "git config --get core.hooksPath",
            "git status",
            "echo git reset --hard",
            "git log -n 5",
            "agent-ready github-rules org/project",
            "npm run test",
        ):
            self.assertEqual(self.guard(command), 0, command)

    def test_turn_hook_runs_only_when_the_turn_changed_files(self) -> None:
        turn = str(self.repo.root / ".claude" / "hooks" / "turn")
        env = {**ENV, "CLAUDE_PROJECT_DIR": str(self.repo.root)}
        self.repo.registry([
            {"id": "no-bad", "layer": "lint", "tier": "commit", "rule": "r", "run": "! grep -rq BAD --include=*.txt ."},
        ])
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
        self.repo.registry([
            {
                "id": "no-unsolicited-markdown",
                "layer": "lint",
                "tier": "commit",
                "rule": "No unsolicited markdown files.",
                "run": "scripts/checks/no-unsolicited-markdown",
                "canary": {"path": "__canary_notes__.md", "content": "# scratch\n", "expect": "unsolicited markdown"},
            }
        ])
        sh(self.repo.root, "git", "add", ".")
        sh(self.repo.root, "git", "commit", "-qm", "kit", "--no-verify")

    def test_canary_and_allowlist_rules(self) -> None:
        self.assertEqual(self.repo.check("--canary").returncode, 0)
        for allowed in (
            "docs/design.md",
            ".claude/notes.md",
            "packages/web/README.md",
            "packages/web/AGENTS.md",
            "packages/web/CLAUDE.md",
            "skills/foo/SKILL.md",
            "packages/web/docs/guide.md",
        ):
            self.repo.write(allowed, "# allowed\n")
        self.assertEqual(self.repo.check("commit").returncode, 0)

        for blocked_path in ("NOTES.md", "packages/web/NOTES.md", "SCRATCH.MD"):
            self.repo.write(blocked_path, "# ad-hoc note\n")
            blocked = self.repo.check("commit")
            self.assertEqual(blocked.returncode, 1, blocked_path)
            self.assertIn(f"{blocked_path}: unsolicited markdown file", blocked.stdout)
            (self.repo.root / blocked_path).unlink()

        self.repo.write("NOTES.md", "# ad-hoc note\n")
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


class BaselineRatchetTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        self.repo.init()
        self.repo.registry([
            {
                "id": "baseline-ratchet",
                "layer": "lint",
                "tier": "commit",
                "rule": "Baselines never grow.",
                "run": "scripts/checks/baseline-ratchet",
                "canary": {
                    "path": ".checks-baselines.canary.json",
                    "content": '{"baselines": [{"name": "canary", "glob": "checks.json", "pattern": "checks", "max": 0}]}\n',
                    "expect": "exceeded max",
                },
            }
        ])

    def _commit_baselines(self) -> None:
        self.repo.write("eslint-suppressions.json", json.dumps({"src/a.ts": {"no-unused-vars": {"count": 2}}}))
        self.repo.write(".swiftlint.baseline", json.dumps([{"rule": "a"}, {"rule": "b"}]))
        self.repo.write(".basedpyright/baseline.json", json.dumps({"files": {"a.py": ["e1", "e2"]}}))
        sh(self.repo.root, "git", "add", ".")
        sh(self.repo.root, "git", "commit", "-qm", "baselines", "--no-verify")

    def test_standard_baselines_ratchet_and_burndown(self) -> None:
        self._commit_baselines()
        self.assertEqual(self.repo.check("commit").returncode, 0)

        self.repo.write("eslint-suppressions.json", json.dumps({"src/a.ts": {"no-unused-vars": {"count": 3}}}))
        self.assertEqual(self.repo.check("commit").returncode, 1)
        self.repo.write("eslint-suppressions.json", json.dumps({"src/a.ts": {"no-unused-vars": {"count": 1}}}))
        shrank = self.repo.check("commit")
        self.assertEqual(shrank.returncode, 0)
        report = json.loads((self.repo.root / ".checks" / "report.json").read_text())
        self.assertIn("baseline shrank from 2 to 1 (-1)", report["results"][0]["output"])

        self.repo.write(".swiftlint.baseline", json.dumps([{"rule": "a"}, {"rule": "b"}, {"rule": "c"}]))
        self.assertEqual(self.repo.check("commit").returncode, 1)
        self.repo.write(".swiftlint.baseline", json.dumps([{"rule": "a"}]))
        self.assertEqual(self.repo.check("commit").returncode, 0)

        self.repo.write(".basedpyright/baseline.json", json.dumps({"files": {"a.py": ["e1", "e2", "e3"]}}))
        self.assertEqual(self.repo.check("commit").returncode, 1)
        self.repo.write(".basedpyright/baseline.json", json.dumps({"files": {"a.py": ["e1"]}}))
        self.assertEqual(self.repo.check("commit").returncode, 0)

    def test_glob_pattern_max_and_canary(self) -> None:
        sh(self.repo.root, "git", "add", ".")
        sh(self.repo.root, "git", "commit", "-qm", "kit", "--no-verify")
        self.assertEqual(self.repo.check("--canary").returncode, 0)

        self.repo.write(
            ".checks-baselines.json",
            json.dumps({"baselines": [{"name": "todo-ratchet", "glob": "src/**/*.py", "pattern": "TODO", "max": 1}]}),
        )
        self.repo.write("src/app.py", "x = 1  # TODO\ny = 2  # TODO\n")
        bad = self.repo.check("commit")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("todo-ratchet: count 2 exceeded max 1", bad.stdout)

        self.repo.write("src/app.py", "x = 1  # TODO\n")
        self.assertEqual(self.repo.check("commit").returncode, 0)


class BoundaryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        self.repo.init()
        self.repo.registry([
            {
                "id": "boundary",
                "layer": "boundary",
                "tier": "commit",
                "rule": "Boundaries hold.",
                "run": "scripts/checks/boundary",
                "canary": {
                    "path": ".checks-boundaries.canary.json",
                    "content": json.dumps({
                        "rules": [
                            {
                                "name": "canary-rule",
                                "from": ["src/**"],
                                "forbid": ["sys"],
                                "message": "canary forbids sys",
                            }
                        ]
                    }),
                    "expect": "canary-rule",
                },
            }
        ])

    def test_js_python_go_rust_and_canary(self) -> None:
        self.repo.write(
            ".checks-boundaries.json",
            json.dumps({
                "rules": [
                    {
                        "name": "client-isolation",
                        "from": ["src/client/**"],
                        "forbid": ["src/server/**", "node:fs", "fs"],
                        "message": "client cannot import server or fs",
                    },
                    {
                        "name": "go-domain",
                        "from": ["internal/domain/**"],
                        "forbid": ["net/http"],
                        "message": "domain stays pure",
                    },
                    {
                        "name": "rust-core",
                        "from": ["crates/core/**"],
                        "forbid": ["std::process*"],
                        "message": "core stays pure",
                    },
                ]
            }),
        )
        self.repo.write("src/client/ok.ts", 'import type { Foo } from "../server/db";\nexport const ok: Foo = 1;\n')
        self.assertEqual(self.repo.check("commit").returncode, 0)

        for rel, body in (
            ("src/client/app.ts", 'import { db } from "../server/db";\nconsole.log(db);\n'),
            ("src/client/fs_node.ts", 'import fs from "node:fs";\nconsole.log(fs);\n'),
            ("src/client/fs_bare.ts", 'import fs from "fs";\nconsole.log(fs);\n'),
            ("src/client/py_direct.py", "import src.server.db\n"),
            ("src/client/py_rel.py", "from ..server import db\n"),
            ("internal/domain/svc.go", 'package domain\nimport "net/http"\nvar _ = http.MethodGet\n'),
            ("crates/core/lib.rs", "use std::process::Command;\n"),
        ):
            self.repo.write(rel, body)
            out = self.repo.check("commit")
            self.assertEqual(out.returncode, 1, rel)
            self.assertIn(rel, out.stdout)
            (self.repo.root / rel).unlink()

        self.repo.write("src/canary_probe.py", "import sys\n")
        self.assertEqual(self.repo.check("--canary").returncode, 0)


class SecretsTest(unittest.TestCase):
    def test_gitleaks_json_parsed_as_critical_finding(self) -> None:
        repo = Repo(self)
        repo.init()
        repo.registry([
            {"id": "secrets", "layer": "security", "tier": "commit", "rule": "No secrets.", "run": "scripts/checks/secrets"},
        ])
        bin_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bin_dir)
        fake = bin_dir / "gitleaks"
        finding = [{"RuleID": "generic-api-key", "StartLine": 42, "Description": "Generic API Key", "File": "src/cfg.py"}]
        fake.write_text(
            "#!/bin/sh\n"
            "printf 'INF scanning repo\\n' >&2\n"
            f"printf '%s\\n' '{json.dumps(finding)}'\n"
            "exit 1\n"
        )
        fake.chmod(0o755)
        env = {**ENV, "PATH": f"{bin_dir}:{ENV.get('PATH', '')}"}
        out = repo.check("commit", env=env)
        self.assertEqual(out.returncode, 1)
        report = json.loads((repo.root / ".checks" / "report.json").read_text())
        findings = report["results"][0]["findings"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["severity"], "critical")
        self.assertEqual(findings[0]["category"], "vulnerability")
        self.assertEqual(findings[0]["path"], "src/cfg.py")
        self.assertEqual(findings[0]["line"], 42)


class CliTest(unittest.TestCase):
    def test_list_and_harness_modes(self) -> None:
        listed = sh(SKILL, str(INIT), "list")
        self.assertEqual(listed.returncode, 0)
        for token in (
            "no-new-comments",
            "baseline-ratchet",
            "boundary",
            "preset:ts",
            "template:verify",
            "template:formal",
            "harness:claude",
            "harness:cursor",
            "hooks:git",
            "ci:github",
        ):
            self.assertIn(token, listed.stdout)

        cursor_repo = Repo(self)
        cursor_repo.write("package.json", "{}")
        rc = cursor_repo.init("--with-configs", "--harness", "cursor", "--no-ci").returncode
        self.assertEqual(rc, 0)
        self.assertTrue((cursor_repo.root / ".cursor" / "rules" / "agent-ready.mdc").is_file())
        self.assertTrue((cursor_repo.root / "AGENTS.md").is_file())
        self.assertTrue((cursor_repo.root / "tsconfig.json").is_file())
        self.assertFalse((cursor_repo.root / ".claude").exists())
        self.assertFalse((cursor_repo.root / "CLAUDE.md").exists())
        self.assertFalse((cursor_repo.root / ".github").exists())

        bare_repo = Repo(self)
        self.assertEqual(bare_repo.init("--harness", "none", "--no-hooks").returncode, 0)
        self.assertFalse((bare_repo.root / ".claude").exists())
        self.assertFalse((bare_repo.root / ".cursor").exists())
        self.assertFalse((bare_repo.root / "AGENTS.md").exists())
        self.assertFalse((bare_repo.root / ".githooks").exists())

    def test_add_standalone_idempotent_and_doctor(self) -> None:
        pieces = ("no-new-comments", "baseline-ratchet", "boundary", "preset:ts", "template:verify", "template:formal")
        standalone = Repo(self)
        out = sh(standalone.root, str(INIT), "add", *pieces, "--repo", str(standalone.root), "--offline")
        self.assertEqual(out.returncode, 0)
        self.assertFalse((standalone.root / "checks.json").exists())
        self.assertTrue((standalone.root / "scripts" / "checks" / "boundary").is_file())
        self.assertTrue((standalone.root / "docs" / "feature-map.md").is_file())
        self.assertTrue((standalone.root / "formal" / "Model.tla").is_file())
        self.assertEqual(sh(standalone.root, str(INIT), "doctor", str(standalone.root)).returncode, 1)

        initialized = Repo(self)
        initialized.init()
        add_first = sh(initialized.root, str(INIT), "add", *pieces, "--repo", str(initialized.root), "--offline")
        self.assertEqual(add_first.returncode, 0)
        ids_first = registry_ids(initialized.root)
        self.assertTrue({"boundary", "verify-smoke", "verify-formal"} <= ids_first)
        checks_text = (initialized.root / "checks.json").read_text()
        add_second = sh(initialized.root, str(INIT), "add", *pieces, "--repo", str(initialized.root), "--offline")
        self.assertEqual(add_second.returncode, 0)
        self.assertEqual((initialized.root / "checks.json").read_text(), checks_text)
        audit = sh(initialized.root, str(INIT), "doctor", str(initialized.root))
        self.assertEqual(audit.returncode, 1)
        self.assertIn("needs a canary", audit.stdout)

    def test_go_bun_master_and_rust_workspace_generation(self) -> None:
        go_repo = Repo(self, branch="master")
        go_repo.write("go.mod", "module example.com/app\n\ngo 1.23\n")
        go_repo.write("bun.lock", "")
        go_repo.write("package.json", "{}")
        go_repo.init("--github")
        wf = (go_repo.root / ".github" / "workflows" / "checks.yml").read_text()
        self.assertIn("branches: [master]", wf)
        self.assertIn("oven-sh/setup-bun", wf)
        self.assertIn("VERSION: 2.15.0", wf)
        self.assertEqual(wf.count("tmp=$(mktemp -d)"), 2)
        checks = json.loads((go_repo.root / "checks.json").read_text())["checks"]
        go_test = next(c for c in checks if c["id"] == "go-test")
        self.assertIn("agent_ready_canary/", go_test["rules"][0]["canary"]["path"])
        self.assertIn("package canary", go_test["rules"][0]["canary"]["content"])
        self.assertEqual(go_test["rules"][0]["canary"]["expect"], "TestCanary")

        rust_ws = Repo(self)
        rust_ws.write("Cargo.toml", '[workspace]\nmembers = ["crates/core"]\n')
        rust_ws.write("crates/core/Cargo.toml", '[package]\nname = "core"\nversion = "0.1.0"\n')
        rust_ws.init()
        ws_checks = json.loads((rust_ws.root / "checks.json").read_text())["checks"]
        clippy = next(c for c in ws_checks if c["id"] == "clippy")
        self.assertIn("--workspace", clippy["run"])
        self.assertEqual(clippy["rules"][0]["canary"]["path"], "crates/core/tests/__canary__.rs")

        rust_glob = Repo(self)
        rust_glob.write("Cargo.toml", '[workspace]\nmembers = ["crates/*"]\n')
        glob_out = rust_glob.init().stdout
        self.assertIn("virtual Cargo workspace detected", glob_out)


class EndToEndTest(unittest.TestCase):
    def test_real_python_repo_e2e_and_canaries(self) -> None:
        repo = Repo(self)
        repo.write("pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\n')
        repo.write("src/__init__.py", "")
        repo.write("src/app.py", "import sys\n\n\ndef add(a: int, b: int) -> int:\n    return a + b + len(sys.argv) * 0\n")
        repo.write("tests/test_app.py", "from src.app import add\n\n\ndef test_add() -> None:\n    assert add(1, 2) == 3\n")
        self.assertEqual(repo.init("--with-configs", "--github").returncode, 0)
        self.assertEqual(
            sh(repo.root, str(INIT), "add", "boundary", "template:verify", "--repo", str(repo.root), "--offline").returncode,
            0,
        )
        repo.write(
            ".checks-boundaries.json",
            json.dumps({"rules": [{"name": "no-os", "from": ["src/**"], "forbid": ["os"], "message": "no os in src"}]}),
        )
        keep_ids = {
            "no-new-comments",
            "no-unsolicited-markdown",
            "baseline-ratchet",
            "boundary",
            "shellcheck",
            "actionlint",
            "verify-smoke",
        }
        data = cast("dict[str, list[dict[str, object]]]", json.loads((repo.root / "checks.json").read_text()))
        kept = [c for c in data["checks"] if str(c["id"]) in keep_ids]
        for entry in kept:
            if entry["id"] == "boundary":
                rules = cast("list[dict[str, object]]", entry["rules"])
                rules[0]["canary"] = {
                    "path": ".checks-boundaries.canary.json",
                    "content": json.dumps({
                        "rules": [{"name": "canary-sys", "from": ["src/**"], "forbid": ["sys"], "message": "no sys"}],
                    }),
                    "expect": "canary-sys",
                }
        if shutil.which("uvx"):
            kept.append({
                "id": "ruff",
                "tier": "commit",
                "run": "uvx ruff@0.14.0 check --output-format json .",
                "rules": [
                    {
                        "rule": "Ruff passes.",
                        "layer": "lint",
                        "canary": {"path": "__canary__.py", "content": "import os\n", "expect": "F401"},
                    }
                ],
            })
        (repo.root / "checks.json").write_text(json.dumps({"checks": kept}, indent=2) + "\n")
        sh(repo.root, "git", "add", ".")
        sh(repo.root, "git", "commit", "-qm", "e2e", "--no-verify")

        repo.write("drive.py", "from src.app import add\nassert add(1, 2) == 3\nprint('sum validated')\n")
        cmd = 'python3 drive.py > "$CHECK_ARTIFACTS_DIR/result.txt"'
        ci_out = repo.check("ci", env={**ENV, "VERIFY_SMOKE_CMD": cmd})
        self.assertEqual(ci_out.returncode, 0, ci_out.stdout + ci_out.stderr)
        self.assertTrue((repo.root / ".checks" / "report.html").is_file())
        self.assertTrue((repo.root / ".checks" / "artifacts" / "verify-smoke" / "smoke-summary.txt").is_file())

        can_out = repo.check("--canary")
        self.assertEqual(can_out.returncode, 0, can_out.stdout + can_out.stderr)
        canary_records = json.loads((repo.root / ".checks" / "canary.json").read_text())
        self.assertGreaterEqual(len(canary_records), 7)
        for rec in canary_records.values():
            self.assertEqual(rec["status"], "proven")


if __name__ == "__main__":
    unittest.main()
