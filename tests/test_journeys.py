from __future__ import annotations

import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from test_kit import ENV, INIT, Repo, sh

DRIVER = str(INIT.parent.parent / "kit/scripts/verify-journey")


class Application(BaseHTTPRequestHandler):
    def reply(self, body: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/html" if self.path == "/" else "application/json")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self) -> None:
        if self.path == "/":
            self.reply('<button onclick="document.querySelector(\'p\').textContent=\'paid\'">Pay</button><p>open</p>')
        elif self.path == "/session/1/element/receipt/text":
            self.reply('{"value":"paid"}')
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/session/1/element" and body["using"] == "accessibility id":
            self.reply(json.dumps({"value": {"element-6066-11e4-a52e-4f735466cecf": body["value"]}}))
        elif self.path == "/session/1/element/pay/click":
            self.reply('{"value":null}')
        elif self.path == "/pay" and body == {"amount": 75}:
            self.reply('{"status":"paid"}')
        else:
            self.send_error(400)


class JourneyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo(self)
        server = HTTPServer(("127.0.0.1", 0), Application)
        self.url = f"http://127.0.0.1:{server.server_port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def exercise(self, driver: str, step: dict[str, Any], expected: str = "paid", **settings: Any) -> None:
        spec = {"driver": driver, "url": self.url, "state": "status", "steps": [{"event": "pay", **step}],
                "initial": "open", "transitions": {"open": {"pay": expected}}, **settings}
        self.repo.write("model.json", json.dumps(spec))
        path = self.repo.root / driver
        proc = sh(self.repo.root, DRIVER, "model.json", env={**ENV, "CHECK_ARTIFACTS_DIR": str(path)})
        self.assertEqual(proc.returncode, int(expected != "paid"), proc.stdout + proc.stderr)
        self.assertEqual(json.loads((path / "trace.json").read_text())[0]["observed"], "paid")

    def test_replayable_exploration_records_failed_prefix(self) -> None:
        script = """import json,sys
from pathlib import Path
event = json.load(sys.stdin)["event"]
counter = Path("counter")
n = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(n+1))
print(json.dumps({"status": "broken" if n == 4 and Path("fault").exists() else event}))
"""
        states = {"open": "open", "paid": "paid"}
        spec: dict[str, Any] = {"driver": "command", "state": "status", "run": ["python3", "-c", script],
                "initial": "open", "transitions": {"open": states, "paid": states},
                "explore": {"actions": {"open": {}, "paid": {}}, "count": 12, "seed": 42}}
        self.repo.write("model.json", json.dumps(spec))
        folder = self.repo.root / "run"
        env = {**ENV, "CHECK_ARTIFACTS_DIR": str(folder)}
        result = sh(self.repo.root, DRIVER, "model.json", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        events = json.loads((folder / "events.json").read_text())
        self.assertEqual(len(events["events"]), 12)
        self.assertEqual(set(events["events"]), set(states))
        self.repo.write("counter", "0")
        self.repo.write("fault", "")
        result = sh(self.repo.root, DRIVER, "model.json", env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Step 5", result.stderr)
        trace = json.loads((folder / "trace.json").read_text())
        self.assertEqual([item["event"] for item in trace], events["events"][:5])
        self.assertEqual(trace[-1]["observed"], "broken")

    def test_api_reports_divergence(self) -> None:
        for expected in ("paid", "refunded"):
            self.exercise("api", {"path": "/pay", "method": "POST", "body": {"amount": 75}}, expected)

    def test_native_wire_protocol(self) -> None:
        for driver in ("mobile", "desktop"):
            self.exercise(driver, {"tap": "pay"}, session=self.url + "/session/1", state="receipt")

    def test_command_reads_only_action(self) -> None:
        code = """import sys,json
assert json.load(sys.stdin) == {'event': 'pay'}
print(json.dumps({'status': 'paid'}))
"""
        self.exercise("command", {}, run=["python3", "-c", code])

    @unittest.skipUnless(os.environ.get("AGENT_READY_BROWSER"), "Install Playwright and Chromium for live browser tests")
    def test_chromium(self) -> None:
        for width in (390, 1280):
            self.exercise("browser", {"click": "button"}, state="p", viewport={"width": width, "height": 800})
            self.assertGreater((self.repo.root / "browser/screen.png").stat().st_size, 500)

    @unittest.skipUnless(os.environ.get("AGENT_READY_BROWSER"), "Install Playwright and Chromium")
    def test_setup_browser_proves_a_real_action_and_recovery(self) -> None:
        repo = self.repo
        model = {"driver": "browser", "serve": "dist", "initial": "open", "state": "#status",
                 "steps": [{"event": "pay", "click": "button"}], "transitions": {"open": {"pay": "paid"}}}
        repo.write("scripts/verify-browser.json", json.dumps(model))
        page = """<p id="status">open</p><button onclick="document.querySelector('p').innerText='paid'">Pay</button>"""
        repo.write("dist/index.html", page)
        repo.init("--github").check_returncode()
        self.assertIn("playwright install --with-deps", (repo.root / ".github/workflows/checks.yml").read_text())
        artifacts = repo.root / ".checks/artifacts/browser"
        for state in ("paid", "broken", "paid"):
            repo.write("dist/index.html", page.replace("paid", state))
            proc = repo.check("ci", "--only", "browser")
            self.assertEqual(proc.returncode, int(state == "broken"), proc.stdout + proc.stderr)
            event = json.loads((artifacts / "trace.json").read_text())[0]
            self.assertEqual((event["action"], event["observed"]), ("click", state))
            self.assertGreater((artifacts / "screen.png").stat().st_size, 500)
