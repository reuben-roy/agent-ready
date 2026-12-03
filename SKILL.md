---
name: agent-ready
description: Set up a repository for agentic coding with one check registry behind git hooks, agent hooks, CI and an HTML report. Use for "make this repo agent-ready", setting up CI, lint, types, pre-commit hooks or coding rules in a new or existing repo, or updating a repo's vendored check kit.
---

# Agent ready

Give every agent in this repo a tight feedback loop. Static checks come first and prose comes last. One command, `scripts/check`, reads one registry, `checks.json`. Git hooks, agent hooks, CI and people all run that same command, and it writes `.checks/report.html`.

Throughout this workflow, `<skill-dir>` means the directory containing this `SKILL.md` (for example `~/.agents/skills/agent-ready`).

The registry is the rule table. Each check is one command run at one `tier`:
- `commit` runs on every commit and on the Claude Code Stop hook, so it stays under about 10 seconds.
- `push` runs before push.
- `ci` covers everything.

A check has a `run` command, an optional `fix`, optional `fail_on` (`critical`, `major`, `warning`, `info`), optional `enabled` / `disabled_rules`, optional `artifacts` globs, and `rules`. Each rule is one sentence the check enforces, with a `layer` (`boundary`, `types`, `lint`, `format`, `test`, `verify`, `formal` or `security`), optional `severity`, and a `canary`. A canary is a file containing a known violation that must turn the check red. One ESLint or Ruff run can enforce a lint rule and a security/boundary rule, each proven by its own canary, and JSON/SARIF output automatically splits severe vulnerabilities (`critical`) from errors (`major`) and small warnings (`warning`).

Work without asking questions. Stop only for credentials or irreversible actions. Choose the strongest mechanism for each rule, in this order: a design that removes the wrong path, a type, a lint whose message names the fix, a test, and prose last.

## 1. Branch and survey

Create a branch, `agent-ready`. If the working tree holds unrelated changes, use a separate git worktree. For a new, empty repo, first scaffold the smallest real project in the requested stack. It needs a manifest, one source file and one real test.

Read the agent docs (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules`, `CONTRIBUTING.md`), the README, CI workflows, hook managers (`.husky`, `.pre-commit-config.yaml`, `lefthook.yml`, lint-staged), and the existing lint, type and test configs.

Done when you have three lists:
- Stacks present.
- Every existing check, with where it runs.
- Every rule sentence in the agent docs.

## 2. Install the kit

Run `<skill-dir>/bin/agent-ready init`. It is safe to rerun, and a rerun updates the vendored kit. Useful flags:
- `--with-configs` copies missing starter tool configs from `<skill-dir>/presets/` for detected stacks without overwriting existing files.
- `--harness <auto|all|claude|cursor|agents|none>` controls which harness files are written (`auto` wires Claude Code plus Cursor when `.cursor/` exists).
- `--no-ci` or `--no-hooks` skips GitHub Actions CI or `.githooks` wiring.
- Run `<skill-dir>/bin/agent-ready list` to browse all modular pieces, `<skill-dir>/bin/agent-ready add <piece> ...` to cherry-pick individual checks/presets/templates/harnesses, and `<skill-dir>/bin/agent-ready doctor` to diagnose local setup.

`init` writes:
- `scripts/check`, `scripts/checks/*` (`no-new-comments`, `no-unsolicited-markdown`, `baseline-ratchet`, `secrets`, `shellcheck`, `actionlint`) and `.githooks/*`.
- Selected harness files: `AGENTS.md` checks block, `.claude/hooks/` (`guard-git` and `turn`) + `.claude/settings.json` + `CLAUDE.md`, and/or `.cursor/rules/agent-ready.mdc`.
- A starter `checks.json` for the detected stacks.
- `.github/workflows/checks.yml` (targeting the repo's default branch with SHA-pinned actions) and `.github/dependabot.yml`.

It also sets `core.hooksPath` (unless `--no-hooks`). Act on every `note:` line it prints.

Done when `scripts/check --list` prints the starter rule table and `<skill-dir>/bin/agent-ready doctor` reports zero failures.

## 3. Make each stack strict

Configure each tool from [references/stacks.md](references/stacks.md) and `<skill-dir>/presets/` (`agent-ready init --with-configs` or `agent-ready add preset:<ts|python|go|rust|swift|universal>`), and install each tool as a pinned dev dependency. Where existing code violates a new setting, follow the ratchet in `references/stacks.md` and burn baselines down using `baseline-ratchet`. Add property-based testing, fuzzing, or performance budget checks (`ci` tier) where logic, parsing, UI flows, or startup/latency budgets need them. Edit `checks.json` so every entry runs a real tool against this repo's real paths. Move canary paths inside the directories each tool actually covers.

Done when `scripts/check ci` exits 0 and every entry invokes a real tool.

## 4. Encode the repo's rules

Take each rule sentence from step 1, audit directory structure against runtime/trust boundaries (client vs server, main vs renderer, domain vs infra, public vs internal), and inspect high-nuance or quick-fix APIs in the codebase:
- Boundaries get clear folder separation and an import restriction or resolver-aware import check (`references/stacks.md`). For cross-stack or custom folder/import rules, run `<skill-dir>/bin/agent-ready add boundary` to install `scripts/checks/boundary` and `.checks-boundaries.json`.
- High-nuance / footgun APIs get the linter's restricted-API rule with a message naming the root-cause replacement (never a workaround).
- Runtime behavior gets a focused test (or property-based test).

**Legacy comment & anti-pattern audit:** If `pstack`'s `no-comments` skill is installed locally (optional), use it; otherwise audit existing comments in source files directly. Convert constraint/sync comments (`do not remove`, `must stay in sync`, `workaround`) into types, lint rules, or tests, fix root causes behind workaround comments, and delete stale or narrating comments so agents do not copy legacy debt.

When an existing tool holds the rule, configure it there. Then add the sentence to that check's `rules`, with its own layer and a canary whose `expect` is the rule's message. Add a new check only when no existing tool can hold the rule. Delete the sentence from the agent docs once its check exists. A rule needing judgment stays as prose, phrased as the positive target behavior.

Done when every rule sentence is either enforced, and you can name its check id, or kept as judgment-only, and you can say why no check can hold it.

## 5. Consolidate to one source of truth

Move every check that lives in an old hook manager or a CI lint/test job into `checks.json`. Then delete the old manager and the duplicated CI job. Keep build, release and deploy workflows. For checks that need macOS, set `"platform": "macos"`. Init generates the `checks-macos` job when a macOS check exists at init time. Rerun init (or `add ci:github --force`) after deleting the workflow if the stack set changed.

Done when each check appears exactly once, in `checks.json`.

## 6. Prove every check bites

Run `scripts/check --canary`. Each canary must go red with its `expect` text and green once removed. A check whose violation cannot live in a file, such as `secrets` (staged commits), may go without a canary. Name it in the reply.

Then prove the wiring. Stage a file with a new narrating comment and run `git commit`. The commit must be rejected with the fix printed. Unstage and delete the file. When `.claude/hooks/guard-git` is installed, pipe `{"tool_input":{"command":"git commit --no-verify -m x"}}` into `.claude/hooks/guard-git` and confirm it exits 2.

Done when every check with a canary shows `proven`, and the wiring probes behaved as described.

## 7. Wire CI

With a GitHub remote, push the branch, open a PR, and drive it green. Then require the `checks` job, plus `checks-macos` if present, on the default branch:

```sh
gh api -X PUT repos/{owner}/{repo}/branches/{branch}/protection --input - <<'JSON'
{"required_status_checks":{"strict":true,"contexts":["checks"]},"enforce_admins":false,"required_pull_request_reviews":null,"restrictions":null}
JSON
```

If the plan rejects branch protection, for example on a private repo on GitHub Free, report the command instead.

macOS runners bill at ten times the Linux rate on private repos. When that matters, point `checks-macos` at a self-hosted runner on the owner's Mac. Heavy Linux jobs can optionally run on an `instabox` runner if the `instabox` skill is installed locally. With no remote, the hooks and `scripts/check` are the whole loop. Say so in the reply.

Done when the PR's checks are green, or you have stated why there is no CI.

## 8. Agent docs and the remaining layers

- **Agent docs & multi-harness skills.** `AGENTS.md` keeps the checks block plus judgment-only rules. `CLAUDE.md` imports it with `@AGENTS.md`. Cursor uses `.cursor/rules/agent-ready.mdc`. Place generated repo skills where the repo's harnesses load them: `.agents/skills/` for cross-agent/Codex discovery, `.claude/skills/` for Claude Code, and `.cursor/skills/` for Cursor (or symlink `.claude/skills` / `.cursor/skills` to `.agents/skills` when appropriate).
- **Matt Pocock skills (optional).** If `setup-matt-pocock-skills/SKILL.md` is installed locally (for example under `~/.agents/skills/`), follow it without its questions and draft review; skip this step if it is not installed. Take each recommended answer: GitHub issues when the remote is GitHub, local markdown otherwise; default triage labels; single-context domain docs. Write its files directly, and put its `## Agent skills` block in `AGENTS.md`.
- **Verification layer (`verify`).** Read [references/verification.md](references/verification.md). If people or programs drive the repo through a UI, CLI/TUI, API, or mobile surface, and it has no verification flow yet, run `<skill-dir>/bin/agent-ready add template:verify` to scaffold `docs/feature-map.md` and `scripts/verify-smoke` (plus register `verify-smoke` in `checks.json`), or build a custom verification skill/driver (optionally using `pstack`'s `create-verification-skill` / `maintain-verification-skill` if installed locally):
  1. A **Feature Map** (*feature -> how users/callers reach it -> what proves it works*).
  2. A **reusable, testable custom CLI/driver** (e.g., `app snapshot`, `app screenshot proof.png`) so agents drive the real surface with minimal tokens.
  3. Register its headless smoke drive as a `verify` rule on the `ci` tier, saving screenshots (`.png`/`.webp`), videos (`.mp4`/`.webm`), or traces under `$CHECK_ARTIFACTS_DIR` (`.checks/artifacts/<check_id>/`) or `"artifacts"` globs so `.checks/report.html` previews them for review. A pure library has no surface of that kind, so its tests cover this layer.
- **Formal verification layer (`formal`) & statecharts.** Read [references/verification.md](references/verification.md). When the repo contains high-cost or subtle invariants — state machines, concurrency/races, retries/idempotency, sync protocols, parsers, or tricky core algorithms — run `<skill-dir>/bin/agent-ready add template:formal` to scaffold `formal/Model.tla`, `formal/Model.cfg`, and `scripts/verify-formal` (and register `verify-formal` in `checks.json`), optionally alongside `pstack`'s `create-formal-verification-skill`, `maintain-formal-verification-skill`, and `statechart` if installed locally. Keep specs **true to the code**, prove each spec **can fail on a broken variant**, ensure **findings stay findings** until fixed in code, wire `tlc` (TLA+), Lean 4 (`lake build`), or a language-native verifier into `checks.json` on the `ci` tier, and output Mermaid statecharts/proof trees (`.mmd`) into `$CHECK_ARTIFACTS_DIR` so reviewers see transitions visually in `.checks/report.html`. For stateless CRUD/simple wrappers, note why `formal` is left empty.

Done when `scripts/check ci` is green again after these additions.

## 9. Report

Run `scripts/check ci --open` (opens `.checks/report.html` immediately and updates the git-tree view live as each check completes; `scripts/check --ui` serves an interactive local UI for toggling rules on/off and serving artifacts, and `scripts/check --disable/--enable` toggles checks or `check:rule` IDs from the CLI). Reply with:
- Each layer and the checks that enforce it.
- Canary results.
- Judgment-only rules.
- Layers left empty, and why.
- The PR link.
