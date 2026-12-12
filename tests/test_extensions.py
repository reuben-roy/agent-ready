from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from compare_models import TASKS, measure
from test_gate import fixture
from test_kit import INIT, Repo, registry_ids, sh


class Extensions(unittest.TestCase):
    def test_native_guards_are_idempotent_and_keep_existing_commands(self) -> None:
        repo = Repo(self)
        repo.write(".cursor/hooks.json", json.dumps({"version": 1, "hooks": {"stop": [{"command": "./ours"}]}}))
        for _ in range(2):
            repo.init("--harness", "all").check_returncode()
        cursor = json.loads((repo.root / ".cursor/hooks.json").read_text())["hooks"]
        codex = json.loads((repo.root / ".codex/hooks.json").read_text())["hooks"]
        self.assertEqual(len(cursor["stop"]), 2)
        self.assertEqual(cursor["stop"][0]["command"], "./ours")
        self.assertEqual(len(codex["PreToolUse"]), 1)
        shell = cursor["beforeShellExecution"][0]["command"]
        for command, permission in (("git commit --no-verify", "deny"), ("git status", "allow")):
            run = sh(repo.root, "sh", "-c", shell, input_=json.dumps({"command": command}))
            self.assertEqual(json.loads(run.stdout)["permission"], permission)
            command_line = codex["PreToolUse"][0]["hooks"][0]["command"]
            run = sh(repo.root / "scripts", "sh", "-c", command_line, input_=json.dumps({"tool_input": {"command": command}}))
            self.assertEqual(run.returncode, 2 if permission == "deny" else 0, run.stderr)
        repo.registry([{"id": "bad", "tier": "commit", "layer": "test", "run": "exit 1", "rule": "cannot pass"}])
        sh(repo.root, "sh", "-c", cursor["beforeSubmitPrompt"][0]["command"], input_="{}").check_returncode()
        repo.write("changed.txt", "edit")
        stop = sh(repo.root, "sh", "-c", cursor["stop"][1]["command"], input_="{}")
        self.assertIn("scripts/check commit is red", json.loads(stop.stdout)["followup_message"])

    def test_new_stacks_have_registered_suites_and_presets(self) -> None:
        for manifest, key, config in [
            ("pom.xml", "jvm-test", "agent-ready-maven.xml"),
            ("build.gradle.kts", "jvm-test", "agent-ready.gradle.kts"),
            ("Gemfile", "rspec", ".rubocop.yml"),
            ("mix.exs", "mix-test", ".formatter.exs"),
            ("CMakeLists.txt", "ctest", ".clang-tidy"),
        ]:
            with self.subTest(manifest=manifest):
                repo = Repo(self)
                repo.write(manifest, "")
                repo.init("--with-configs", "--github").check_returncode()
                self.assertIn(key, registry_ids(repo.root))
                self.assertTrue((repo.root / config).is_file())

    @unittest.skipUnless(shutil.which("cmake"), "requires cmake")
    def test_real_ctest_rejects_an_empty_suite(self) -> None:
        repo = Repo(self)
        project = "cmake_minimum_required(VERSION 3.24)\nproject(case NONE)\nenable_testing()\n"
        repo.write("CMakeLists.txt", project)
        repo.init().check_returncode()
        self.assertNotEqual(repo.check("ci", "--only", "ctest").returncode, 0)
        repo.write("CMakeLists.txt", project + "add_test(NAME test COMMAND cmake -E true)\n")
        result = repo.check("ci", "--only", "ctest")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_independent_criteria_cannot_come_from_candidate(self) -> None:
        repo = fixture(self)
        cli = (str(INIT), "gate", "--acceptance")
        self.assertNotEqual(sh(repo.root, *cli, "orders.py").returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "accept.py"
            for status in (0, 1):
                script.write_text(f"raise SystemExit({status})")
                self.assertEqual(sh(repo.root, *cli, str(script)).returncode, status)

    def test_replay_without_a_model(self) -> None:
        for choice in range(3):
            trial = measure(TASKS[0], choice, True)
            self.assertTrue(trial["ordinary"])
            self.assertEqual(trial["gate"], choice != 1)
            self.assertEqual(trial["acceptance"], choice == 0)
            self.assertEqual(trial["correct"], choice == 0)
