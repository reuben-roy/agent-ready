# agent-ready

A reusable skill and zero-daemon check kit for making any repository safe and fast for autonomous coding agents.

Inspired by Lauren Tan's (`@poteto`) AI Engineer talk *"All Code Is Slop (Except Mine)"*: put deterministic checks first, verification second, and prose last — all driven by one registry (`checks.json`) and one runner (`scripts/check`).

## What it sets up

- **One check registry (`checks.json`) & runner (`scripts/check`)** shared across git hooks (`pre-commit`, `pre-push`), Claude Code hooks (`PreToolUse`, `Stop`), GitHub Actions CI, and people.
- **Tiers:** `commit` (fast, <10s), `push`, and `ci` (full suite + verification/formal checks).
- **Canary verification (`scripts/check --canary`):** plants known violations and proves every check actually goes red with its expected message and returns green when removed.
- **Live HTML report & interactive rule toggles:** `scripts/check --open` streams live git-tree progress to `.checks/report.html` with severity tiers (`critical`, `major`, `warning`, `info`) and verification artifacts; `scripts/check --ui` serves a local UI to toggle checks/rules on and off.
- **Built-in universal guards:**
  - `no-new-comments`: blocks new narrating comments across 30+ languages (allows directives and URL-cited external constraints).
  - `no-unsolicited-markdown`: blocks stray `.md`/`.mdx` notes outside approved docs and agent directories.
  - `secrets`: gitleaks scan on staged/CI changes.
  - `shellcheck` & `actionlint`: lints shell scripts and GitHub workflows.
- **Multi-stack detection (`bin/agent-ready init`):** auto-detects Node/TypeScript, Python, Swift, Go, and Rust, with manifest hints for Maven/Gradle, Ruby, CMake, and Elixir, and detailed strictness/boundary/property-testing/formal-verification guides in `references/stacks.md`.

## Install as an agent skill

Clone into your global skills directory (or symlink from your checkout):

```sh
git clone https://github.com/reuben-roy/agent-ready.git ~/.agents/skills/agent-ready
```

Then give any coding agent the prompt in [PROMPT.md](PROMPT.md) (or invoke `$agent-ready` / `/agent-ready` depending on your harness).

## Direct CLI usage

```sh
~/.agents/skills/agent-ready/bin/agent-ready init /path/to/repo
```

Inside a configured repo:

```sh
scripts/check commit       # fast pre-commit tier
scripts/check              # push tier
scripts/check ci --open    # full CI tier + live HTML report
scripts/check --fix        # run autofixes and recheck
scripts/check --canary     # prove every check bites
scripts/check --ui         # local UI to toggle checks/rules
```

## Repo layout

- `SKILL.md` — end-to-end agent workflow for onboarding any repository.
- `PROMPT.md` — single-prompt entrypoint to paste into any agent.
- `bin/agent-ready` — installer & stack detector (`init`).
- `kit/` — vendored check runner (`scripts/check`), universal checks, `.githooks/`, and `.claude/hooks/`.
- `references/stacks.md` — strict tool configs, boundaries, property/fuzz testing, formal verification, and baseline ratchets.
- `docs/roadmap.md` — known bugs and planned hardening before public release.
- `tests/` — kit linter (`tests/lint`) and unit tests (`tests/test_kit.py`).

## Development & testing

```sh
./tests/lint
python3 -m unittest discover -s tests -v
```
