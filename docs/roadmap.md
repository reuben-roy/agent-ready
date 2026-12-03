# Roadmap

## Completed in v0.2

- **Artifact serving in `--ui` mode & stale artifact cleanup (`kit/scripts/check`):** `serve_ui` serves `.checks/` and allowlisted repo-relative verification artifacts with path-traversal protection, and `evaluate_check` clears `.checks/artifacts/<check_id>/` before each run.
- **Visual Mermaid statecharts (`kit/scripts/check`):** `.mmd`/`.mermaid` artifacts render visually in `.checks/report.html` alongside source fallback.
- **Go & Rust hardening (`bin/agent-ready`):** Go canaries live in an isolated `agent_ready_canary` subpackage with non-empty `go-test` expectations; `golangci-lint` is pinned and verified inside a temp dir in CI; Rust supports virtual workspaces (`--workspace` + member canary detection).
- **Monorepo markdown guard (`kit/scripts/checks/no-unsolicited-markdown`):** allows standard documentation filenames (`README.md`, `AGENTS.md`, `CLAUDE.md`, `SKILL.md`) inside nested package directories.
- **Enforced baseline-debt ratchet (`kit/scripts/checks/baseline-ratchet`):** tracks suppression/baseline files and fails if debt grows.
- **Portable verification & formal templates (`templates/`, `references/verification.md`):** bundled `template:verify` and `template:formal` scaffolds plus a dedicated verification reference guide.
- **Modular CLI & multi-harness support (`bin/agent-ready`):** added `list`, `add`, `doctor`, `--with-configs`, `--harness`, `--no-ci`, `--no-hooks`, Cursor `.cursor/rules/agent-ready.mdc`, and starter `presets/`.
- **MIT License & repo polish:** added `LICENSE` and portable skill paths.

## Future Work

- **Native Cursor/Codex pre-tool hook integration:** wire equivalent `guard-git` and turn-end checks natively for Cursor and Codex once their hook APIs stabilize, while keeping `.githooks` and CI as the universal backstop.
- **Package manager distribution:** distribute `agent-ready` via `brew`, `uv tool install`, and `npx` alongside the git-clone skill installation.
- **Additional stack presets:** expand `presets/` and stack auto-detection with strict starter configurations for Java/Kotlin (Maven/Gradle), Ruby, C/C++ (CMake), and Elixir.
- **CI end-to-end fixture matrix:** run end-to-end smoke checks (`init` + `scripts/check ci` + `--canary` + `--ui`) across live Node, Python, Go, and Rust toolchains in CI.
