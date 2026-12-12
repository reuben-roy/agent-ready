# agent-ready

Give your coding agent one instruction.

> Set up this project with `$agent-ready`.

Agent Ready installs local checks and a second verification step that compares committed work with an approved Git revision. If an agent breaks a price calculation and edits the test to accept the wrong amount, the gate can replay the old test against the new code and block the change.

**GitHub is optional.** Start with local Git. For a GitHub origin, the installer also generates an Actions pipeline unless you choose `--no-ci`. See the [setup prompt](PROMPT.md) and [owner guide](docs/gate.md).

### What the owner sees

Open `.checks/decision.html` to see which behaviors were checked, what changed, what needs a decision and where evidence is missing. The result includes both commit IDs. A passing check tells you only what that check exercised.

The first installation requires a review before it can serve as the trusted baseline. For stronger independence, run the installed CLI outside the candidate's write access, with separate credentials and a trusted pipeline definition. Local hooks offer feedback and can be bypassed by a user with full machine access.

Inspired by Lauren Tan's (`@poteto`) AI Engineer talk *"All Code Is Slop (Except Mine)"*: put deterministic checks first, runtime/formal verification second, and prose last — with a fast check runner and a separate change review.

## What it provides

- **Protection review** checks the runner, registry, hooks, CI, verification scripts, tool settings and project-defined protected paths against the accepted commit.
- **Regression checks** replay changed tests, flag lost assertions and skip directives, and deliberately break selected behavior in a temporary clone to verify that tests catch it.
- **Owner policy** in `.agent-ready.json` maps nested projects and user journeys to tests, fresh evidence, review paths, exceptions and targeted mutations.

- **One check registry (`checks.json`) & runner (`scripts/check`)** shared across git hooks (`pre-commit`, `pre-push`), Claude Code hooks (`PreToolUse`, `Stop`), GitHub Actions CI, and people.
- **Tiers:** `commit` (fast, <10s), `push`, and `ci` (full suite + `verify`/`formal` checks).
- **Canary verification (`scripts/check --canary`):** plants known violations and proves each configured canary goes red with its expected message and returns green when removed.
- **Live HTML report & interactive rule UI:** `scripts/check --open` streams live git-tree progress to `.checks/report.html` with severity tiers (`critical`, `major`, `warning`, `info`), Mermaid statecharts, and verification artifacts; `scripts/check --ui` serves a local UI to toggle checks/rules and inspect artifacts.
- **Built-in universal checks (`kit/scripts/checks/`):**
  - `no-new-comments`: blocks new narrating comments across 30+ languages (allows directives and URL-cited external constraints).
  - `no-unsolicited-markdown`: blocks stray `.md`/`.mdx` notes outside approved docs, package READMEs, and agent directories.
  - `baseline-ratchet`: tracks baseline debt and suppression counts in `.checks-baselines.json` and rejects new unapproved baseline counts.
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

After the agent has configured application checks and committed the setup, use the trusted installation from the target root.

```sh
agent_ready="$HOME/.agents/skills/agent-ready/bin/agent-ready"
"$agent_ready" gate --setup
# Owner only, after inspecting the setup
"$agent_ready" approve FULL_REVIEWED_COMMIT_ID
# After committing a change
"$agent_ready" gate --request "Reject negative quantities"
```

The optional `github-rules OWNER/REPO` command previews an additive ruleset. Installation never changes hosted permissions automatically. See the [owner guide](docs/gate.md) before enabling enforcement.

For day-to-day feedback inside a configured repo:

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

- `bin/agent-ready` — CLI (`list`, `init`, `add`, `doctor`, `gate`, `approve`, `github-rules`) & stack detector.
- `kit/` — vendored check runner (`scripts/check`) and gate (`scripts/gate`), universal checks (`scripts/checks/*`), `.githooks/`, `.claude/hooks/`, and `.cursor/rules/agent-ready.mdc`.
- `presets/` — editable starter strictness configs for `ts`, `python`, `go`, `rust`, `swift`, and `universal`.
- `templates/` — starter verification (`templates/verify/`) and formal (`templates/formal/`) scaffolds.
- `references/` — detailed guides for [stack configs](references/stacks.md) and [verification & formal specs](references/verification.md).
- `SKILL.md` — end-to-end agent workflow for onboarding any repository.
- `PROMPT.md` — portable single-prompt entrypoint for coding agents.
- `docs/roadmap.md` — release summary and future roadmap.
- `tests/` — kit linter (`tests/lint`) and unit tests (`tests/test_kit.py`) and regression benchmark (`tests/test_gate.py`).
- `LICENSE` — MIT License.

## Development & testing

```sh
./tests/lint
python3 -m unittest discover -s tests -v
```

The full Python installation fixture needs uv and Gitleaks. It installs pinned tooling in a disposable project. Run just the behavioral benchmark with `python3 -m unittest discover -s tests -p test_gate.py -v`.
