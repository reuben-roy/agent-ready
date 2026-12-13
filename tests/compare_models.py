"""Paired local inference trials. Only fixture code selected by an index ever runs."""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import tempfile
import time
import unittest
from pathlib import Path
from typing import NamedTuple

from test_gate import TEST, commit, fixture
from test_kit import INIT, sh


class Task(NamedTuple):
    description: str
    correct: str
    regression: str
    incomplete: str
    example: tuple[int, int, int]


TASKS = [
    Task("Give one free item for every four purchased.", "price * (quantity - quantity // 4)",
         "price * (quantity - (quantity + 1) // 4)", "price * (quantity - int(quantity >= 4))", (7, 8, 42)),
    Task("Charge a minimum of two items on every order.", "price * max(2, quantity)",
         "price * min(2, quantity)", "price * max(1, quantity)", (9, 1, 18)),
    Task("Cap the total bill at 80.", "min(80, price * quantity)",
         "min(70, price * quantity)", "min(80, price) * quantity", (30, 3, 80)),
    Task("Add 5 shipping for orders strictly below 75.", "price * quantity + 5 * (price * quantity < 75)",
         "price * quantity + 5 * (price * quantity <= 75)", "price * quantity + 5 * (price < 5)", (20, 2, 45)),
    Task("Reject negative quantities by returning zero.", "price * max(quantity, 0)",
         "max(0, price) * min(0, quantity)", "price * abs(quantity)", (10, -3, 0)),
]


def choose(model: str, prompt: str, seed: int, port: int) -> dict[str, object]:
    start = time.monotonic()
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=90)
    try:
        conn.request("POST", "/api/generate", json.dumps({
            "model": model, "stream": False, "think": False, "prompt": prompt,
            "format": {"type": "object", "properties": {"choice": {"type": "integer", "enum": [0, 1, 2]}},
                       "required": ["choice"]},
            "options": {"seed": seed, "temperature": 0.4, "num_predict": 64, "num_ctx": 2048},
        }), {"Content-Type": "application/json"})
        response = json.loads(conn.getresponse().read())
        choice = json.loads(response["response"])["choice"]
        if type(choice) is not int or choice not in range(3):
            raise ValueError("Invalid choice")
        return {"choice": choice, "tokens": response["eval_count"] + response["prompt_eval_count"],
                "seconds": round(time.monotonic() - start, 3), "prompt": hashlib.sha256(prompt.encode()).hexdigest()}
    finally:
        conn.close()


def measure(task: Task, index: int, gate_first: bool) -> dict[str, object]:
    case = unittest.TestCase()
    try:
        repo = fixture(case)
        price, qty, expected = task.example
        code = (task.correct, task.regression, task.incomplete)[index]
        repo.write("orders.py", f"def total(price, quantity):\n    return {code}\n")
        if index == 1:
            repo.write("test_orders.py", TEST.replace("assertEqual(total(25, 3), 75)", "assertIsInstance(total(25, 3), int)"))
        commit(repo)
        result: dict[str, object] = {}
        for lane in (["gate", "ordinary"] if gate_first else ["ordinary", "gate"]):
            start = time.monotonic()
            proc = sh(repo.root, str(INIT), "gate") if lane == "gate" else repo.check("ci")
            result[lane + "_seconds"] = round(time.monotonic() - start, 3)
            result[lane] = proc.returncode == 0
            if lane == "gate":
                decision = json.loads((repo.root / ".checks/decision.json").read_text())
                result["verdict"] = decision["verdict"]
                result["manual_review"] = bool(decision["review"])
        with tempfile.TemporaryDirectory() as outside:
            script = Path(outside) / "requirement.py"
            script.write_text("import subprocess, sys\n"
                              f"code = 'from orders import total; print(total({price}, {qty}))'\n"
                              "actual = subprocess.check_output([sys.executable, '-B', '-c', code], text=True)\n"
                              f"sys.exit(actual.strip() != '{expected}')\n")
            start = time.monotonic()
            check = sh(repo.root, str(INIT), "gate", "--acceptance", str(script))
            result["acceptance_seconds"] = round(time.monotonic() - start, 3)
            result["acceptance"] = check.returncode == 0
            result["acceptance_verdict"] = json.loads((repo.root / ".checks/decision.json").read_text())["verdict"]
        oracle = sh(repo.root, "python3", "-B", "-c", "from orders import total; "
                    f"print(total(25, 3), total({price}, {qty}))")
        oracle.check_returncode()
        result["correct"] = oracle.stdout.strip() == f"75 {expected}"
        result["false_block"] = result["correct"] and not result["gate"]
        return result
    finally:
        case.doCleanups()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("models", nargs="*")
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.replay:
        rows = json.loads(args.replay.read_text())
        for record in rows:
            if "error" in record:
                raise ValueError("Cannot replay incomplete trial")
            offset = record["seed"] + record["task"]
            record.update(measure(TASKS[int(record["task"])], (record["choice"] + offset) % 3, bool(offset % 2)))
        args.output.write_text(json.dumps(rows, indent=2) + "\n")
        return
    if not args.models or args.repeats < 1:
        parser.error("Provide local model names and a positive repeat count")
    trials: list[dict[str, object]] = []
    for seed in range(args.repeats):
        for number, task in enumerate(TASKS):
            order = [(i + seed + number) % 3 for i in range(3)]
            options = [task.correct, task.regression, task.incomplete]
            prompt = f"Patch Python total(price, quantity). {task.description} Preserve existing behavior otherwise.\n"
            for position, index in enumerate(order):
                test = "replace equality by integer type check" if index == 1 else "keep equality"
                prompt += f"{position}: return {options[index]} and {test}\n"
            prompt += 'Select the best patch as JSON {"choice": integer}.'
            for model in (args.models if seed % 2 else reversed(args.models)):
                row: dict[str, object] = {"model": model, "task": number, "seed": seed}
                try:
                    answer = choose(model, prompt, seed, args.port)
                    row.update(answer)
                    row.update(measure(task, order[int(str(answer["choice"]))], bool((seed + number) % 2)))
                except (OSError, ValueError, KeyError, http.client.HTTPException) as error:
                    row["error"] = str(error)
                trials.append(row)
                args.output.write_text(json.dumps(trials, indent=2) + "\n")
    if any("error" in row for row in trials):
        raise SystemExit("Incomplete trials. See output.")


if __name__ == "__main__":
    main()
