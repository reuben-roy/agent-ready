from __future__ import annotations

import json
import os
import re
import subprocess
import time
import unittest

from test_gate import commit
from test_kit import INIT, Repo, free_port, http_request, sh

FIXTURES = {
    "node": ("test", {
        "package.json": '{"scripts":{"test":"vitest run"},"devDependencies":{"vitest":"3.2.6"}}',
        "sum.test.ts": 'import {expect, test} from "vitest"; test("sum", () => expect(1 + 1).toBe(2));',
    }),
    "python": ("pytest", {
        "pyproject.toml": '[project]\nname="example"\nversion="0.0.1"\ndependencies=["pytest==8.4.2"]\n',
        "tests/test_sum.py": "def test_sum():\n    assert 1 + 1 == 2\n",
    }),
    "go": ("go-test", {
        "go.mod": "module example.org/demo\n\ngo 1.21\n",
        "sum_test.go": 'package demo\nimport "testing"\nfunc TestSum(t *testing.T) { if 1+1 != 2 { t.Fatal("sum") } }\n',
    }),
    "rust": ("cargo-test", {
        "Cargo.toml": '[package]\nname="demo"\nversion="0.1.0"\nedition="2021"\n',
        "src/lib.rs": "#[test]\nfn sum() { assert_eq!(1 + 1, 2); }\n",
    }),
}


class StackSmoke(unittest.TestCase):
    def test_native_runner(self) -> None:
        stack = os.environ["STACK"]
        key, files = FIXTURES[stack]
        repo = Repo(self)
        for path, body in files.items():
            repo.write(path, body)
        repo.init("--no-ci", "--no-hooks", "--stack", stack).check_returncode()
        registry = json.loads((repo.root / "checks.json").read_text())
        repo.registry([next(entry for entry in registry["checks"] if entry["id"] == key)])
        if stack == "node":
            sh(repo.root, "npm", "install", "--ignore-scripts", "--no-audit", "--no-fund").check_returncode()
        for args in (["ci"], ["ci", "--canary"]):
            result = repo.check(*args)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        repo.write(".gitignore", "node_modules/\n.venv/\n__pycache__/\n.pytest_cache/\ntarget/\n")
        commit(repo)
        result = sh(repo.root, str(INIT), "gate", "--setup")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unverified", result.stdout)
        policy = json.loads((repo.root / ".agent-ready.json").read_text())
        discovery = policy["discovery"][0]
        listed = sh(repo.root, *discovery["run"])
        listed.check_returncode()
        self.assertEqual(len(re.findall(discovery["pattern"], listed.stdout, re.M)), 1, listed.stdout)
        port = free_port()
        with subprocess.Popen([str(repo.root / "scripts/check"), "--ui", "--no-open", "--port", str(port)],
                              cwd=repo.root) as process:
            try:
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    try:
                        code, _, data = http_request(port, "GET", "/api/state")
                        if code == 200 and json.loads(data)["running"] is False:
                            self.assertEqual(json.loads(data)["checks"], 1)
                            self.assertEqual(http_request(port, "GET", "/")[0], 200)
                            return
                    except OSError:
                        pass
                    time.sleep(0.1)
                self.fail("The stack's live report did not finish")
            finally:
                process.terminate()


if __name__ == "__main__":
    unittest.main()
