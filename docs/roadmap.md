# Roadmap & Pre-Release Backlog

Tracked gaps and bugs to address before opening `agent-ready` publicly.

## Known Bugs to Fix

1. **Serve verification artifacts in `--ui` mode (`kit/scripts/check`):**
   `serve_ui`'s `do_GET` currently returns `report.html` for all paths other than `/api/state`, which breaks `<img src>`, `<video src>`, and artifact links under `scripts/check --ui`. Serve `.checks/` and allowlisted repo-relative artifact paths safely with proper MIME types and path-traversal protection.
2. **Clear stale artifacts before each check run (`kit/scripts/check`):**
   `evaluate_check` should create and clean `.checks/artifacts/<check_id>/` before executing a check so stale screenshots/videos/diagrams from previous runs never leak into the current report.
3. **Render Mermaid statecharts visually (`kit/scripts/check`):**
   `.mmd`/`.mermaid` artifacts currently render as raw `<pre>` blocks in `report.html`. Render Mermaid diagrams visually (or support embedded `.html`/`.svg` statecharts alongside source fallback).
4. **Harden Go and Rust starter configs (`bin/agent-ready`):**
   - Give `go-test` a non-empty `expect` string and avoid `package main` collisions in Go library repos (e.g., detect root package name or place canary in an isolated package).
   - Pin `golangci-lint` in generated GitHub Actions CI instead of `@latest` (and handle v2 module path).
   - Verify Go and Rust canaries against real sample repos in `tests/test_kit.py` when toolchains are available.
5. **Avoid monorepo false positives in `no-unsolicited-markdown` (`kit/scripts/checks/no-unsolicited-markdown`):**
   Allow standard filenames (`README.md`, `AGENTS.md`, `CLAUDE.md`, `SKILL.md`) in nested package directories (e.g., `packages/*/README.md`) instead of only at repo root.

## Deeper Hardening

1. **Enforced baseline-debt ratchet:**
   Add a check (or built-in `scripts/check` metric) that tracks baseline sizes (`eslint-suppressions.json`, `.swiftlint.baseline`, basedpyright baseline, legacy comment counts), fails if a baseline grows, and surfaces burn-down progress in `report.html`.
2. **Self-contained / synced verification & formal skills:**
   Ensure `SKILL.md` doesn't depend on stale local `pstack` checkouts — either bundle lightweight portable verification/formal/statechart templates or provide a clean setup/sync command for `pstack` skills (`create-verification-skill`, `create-formal-verification-skill`, `statechart`).
3. **Multi-harness hook parity:**
   Explore safe, non-invasive hook/guard wiring for Cursor, Codex, and other harnesses alongside Claude Code (`guard-git`, turn-end check), while keeping `.githooks` + CI as the universal backstop.
4. **End-to-end fixture validation:**
   Add end-to-end smoke tests exercising `agent-ready init` + `scripts/check ci` + `scripts/check --canary` + `scripts/check --ui` across real minimal repos (TS, Python, Go, Rust) in CI.
5. **Open-source polish:**
   Pick and add a `LICENSE`, add `npx skills add` compatibility metadata if needed, and dogfood `agent-ready` on this repository itself.
