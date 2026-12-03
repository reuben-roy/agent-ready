# agent-ready

Modular, editable check software and an agent skill for making any repository fast and safe for autonomous coding — usable with Claude Code, Cursor, Codex, Antigravity, or plain git and CI with no AI agent at all.

Inspired by Lauren Tan's (`@poteto`) AI Engineer talk *"All Code Is Slop (Except Mine)"*: put deterministic checks first, runtime/formal verification second, and prose last — all driven by one editable registry (`checks.json`) and one zero-daemon runner (`scripts/check`).

## What it provides

- **One check registry (`checks.json`) & runner (`scripts/check`)** shared across git hooks (`pre-commit`, `pre-push`), Claude Code hooks (`PreToolUse`, `Stop`), GitHub Actions CI, and people.
- **Tiers:** `commit` (fast, <10s), `push`, and `ci` (full suite + `verify`/`formal` checks).
- **Canary verification (`scripts/check --canary`):** plants known violations and proves every check goes red with its expected message and returns green when removed.
- **Live HTML report & interactive rule UI:** `scripts/check --open` streams live git-tree progress to `.checks/report.html` with severity tiers (`critical`, `major`, `warning`, `info`), Mermaid statecharts, and verification artifacts; `scripts/check --ui` serves a local UI to toggle checks/rules and inspect artifacts.
- **Built-in universal checks (`kit/scripts/checks/`):**
  - `no-new-comments`: blocks new narrating comments across 30+ languages (allows directives and URL-cited external constraints).
  - `no-unsolicited-markdown`: blocks stray `.md`/`.mdx` notes outside approved docs, package READMEs, and agent directories.
  - `baseline-ratchet`: tracks baseline debt and suppression counts in `.checks-baselines.json` so debt never grows.
  - `boundary`: enforces folder/import boundary rules configured in `.checks-boundaries.json`.
  - `secrets`: gitleaks scan on staged/CI changes.
  - `shellcheck` & `actionlint`: wrapper scripts using local binaries or `uvx`.
- **Editable presets & templates:** starter strict configs in `presets/` (`ts`, `python`, `go`, `rust`, `swift`, `universal`) and portable starter templates in `templates/` (`verify`, `formal`).
- **Multi-stack detection & multi-harness support:** auto-detects Node/TypeScript (npm/pnpm/yarn/bun), Python, Swift, Go, and Rust (including virtual workspaces), and supports `AGENTS.md`, Claude Code (`.claude/` + `CLAUDE.md`), and Cursor (`.cursor/rules/agent-ready.mdc`).

## Prerequisites

- **Required:** `python3` (3.9+) and `git`.
- **Recommended local tools:** `gitleaks` (for `secrets`), plus `shellcheck` and `actionlint` (or [`uv`](https://docs.astral.sh/uv/) so `uvx` runs them on demand).
- Run `bin/agent-ready doctor` inside any repo to verify local prerequisites and wiring.

## Install & CLI usage

Clone anywhere (or into your skills directory for agent discovery):

```sh
git clone https://github.com/reuben-roy/agent-ready.git ~/.agents/skills/agent-ready
```

Browse the modular catalog, initialize a repository, cherry-pick individual pieces, or diagnose an existing setup:

```sh
# Browse every modular piece (runner, checks, presets, templates, harnesses, hooks, CI)
bin/agent-ready list

# Full setup in a repo (safe to rerun; updates vendored scripts without overwriting checks.json)
bin/agent-ready init /path/to/repo

# Full setup + starter tool configs, choosing harness integration or skipping CI/hooks
bin/agent-ready init /path/to/repo --with-configs --harness cursor
bin/agent-ready init /path/to/repo --harness none --no-ci

# Cherry-pick individual pieces into any repo (with or without checks.json)
bin/agent-ready add boundary --repo /path/to/repo
bin/agent-ready add template:verify template:formal --repo /path/to/repo
bin/agent-ready add preset:ts harness:cursor --repo /path/to/repo
bin/agent-ready add runner no-new-comments hooks:git --repo /path/to/repo

# Diagnose git hooks, scripts/check, checks.json, local binaries, and harnesses
bin/agent-ready doctor /path/to/repo
```

Inside a configured repo:

```sh
scripts/check commit       # fast pre-commit tier
scripts/check              # push tier
scripts/check ci --open    # full CI tier + live HTML report
scripts/check --fix        # run autofixes and recheck
scripts/check --canary     # prove every check bites
scripts/check --ui         # local UI to toggle checks/rules and view artifacts
```

To use as an agent skill, give any coding agent the prompt in [PROMPT.md](PROMPT.md) (or invoke `$agent-ready` / `/agent-ready` depending on your harness).

## Repo layout

- `bin/agent-ready` — CLI (`list`, `init`, `add`, `doctor`) & stack detector.
- `kit/` — vendored check runner (`scripts/check`), universal checks (`scripts/checks/*`), `.githooks/`, `.claude/hooks/`, and `.cursor/rules/agent-ready.mdc`.
- `presets/` — editable starter strictness configs for `ts`, `python`, `go`, `rust`, `swift`, and `universal`.
- `templates/` — starter verification (`templates/verify/`) and formal (`templates/formal/`) scaffolds.
- `references/` — detailed guides for [stack configs](references/stacks.md) and [verification & formal specs](references/verification.md).
- `SKILL.md` — end-to-end agent workflow for onboarding any repository.
- `PROMPT.md` — portable single-prompt entrypoint for coding agents.
- `docs/roadmap.md` — release summary and future roadmap.
- `tests/` — kit linter (`tests/lint`) and unit tests (`tests/test_kit.py`).
- `LICENSE` — MIT License.

## Development & testing

```sh
./tests/lint
python3 -m unittest discover -s tests -v
```
