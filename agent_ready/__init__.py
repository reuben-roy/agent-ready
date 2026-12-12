from __future__ import annotations

import runpy
from pathlib import Path


def main() -> None:
    runpy.run_path(str(Path(__file__).parent / "bin/agent-ready"), run_name="__main__")
