from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from test_gate import ORDER, commit, fixture
from test_kit import INIT, Repo, sh

IMAGE = os.environ.get("AGENT_READY_TEST_IMAGE", "")


@unittest.skipUnless(IMAGE, "Provide AGENT_READY_TEST_IMAGE for offline Docker tests")
class Isolation(unittest.TestCase):
    def test_gate_and_protection(self) -> None:
        repo = fixture(self)
        args = [str(INIT), "sandbox", "--image", IMAGE]
        repo.write("orders.py", ORDER + "\n")
        commit(repo)
        run = sh(repo.root, *args)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("Verified", run.stdout)
        repo.write("scripts/check", "exit 0")
        commit(repo)
        run = sh(repo.root, *args)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Protected configuration changed", run.stdout)

    def test_full_universal_suite_and_external_criteria(self) -> None:
        repo = Repo(self)
        repo.init("--github", "--harness", "none").check_returncode()
        registry = json.loads((repo.root / "checks.json").read_text())
        registry["checks"].append({"id": "sum", "tier": "push", "run": "python3 -B -m unittest",
                                   "rules": [{"rule": "Sum passes", "layer": "test", "canary": {
                                       "path": "test_fail.py", "content": "raise AssertionError('probe')",
                                       "expect": "AssertionError: probe"}}]})
        repo.write("checks.json", json.dumps(registry))
        repo.write("test_sum.py",
                   "import unittest\nclass Math(unittest.TestCase):\n def test_sum(self): self.assertEqual(1+1,2)\n")
        base = commit(repo)
        repo.write("public.txt", "proof")
        commit(repo)
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "accept.py"
            script.write_text("from pathlib import Path\nassert Path('public.txt').read_text() == 'proof'\n")
            script.chmod(0o644)
            result = sh(repo.root, str(INIT), "sandbox", "--image", IMAGE, "--base", base, "--acceptance", str(script))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Owner acceptance test passed", result.stdout)

    def test_offline_no_host_writes_or_credentials(self) -> None:
        repo = fixture(self)
        repo.write(".gitignore", "private\n")
        commit(repo)
        repo.write("private", "host only")
        run = sh(repo.root, str(INIT), "sandbox", "--image", IMAGE, "--", "sh", "-ec",
                 'test "$(id -u)" = 65532; test ! -e private; test ! -w /gate; test ! -e /var/run/docker.sock; '
                 'test -z "$HOST_ONLY"; test "$(wc -l < /proc/net/route)" = 1; echo changed > orders.py',
                 env={**os.environ, "HOST_ONLY": "hidden"})
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual((repo.root / "orders.py").read_text(), ORDER)
