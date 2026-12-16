# Agent Ready

Give your coding agent one instruction.

> Set up this project with `$agent-ready`. Find what users rely on, test it, and show me a deliberate mistake getting caught. Leave approvals and publishing to me.

**You describe what should work. Your agent has to show its work.** Agent Ready sets up repeatable checks for coding mistakes, unused code and broken behavior. It also flags changes to the rules and tests used to judge the agent’s work.

For example, three $25 items should cost $75. An agent could break the calculation and weaken the test to accept any positive amount. Agent Ready runs the old test against the new code and shows the wrong total in the owner report. For a new requirement, such as free shipping at $75, you also need a test for that new behavior.

**GitHub is optional.** You can work entirely in local Git. GitHub projects get an Actions pipeline by default. An independently managed workflow is available for organizations that want enforcement outside the project.

## Start here

If the skill is already installed, use the prompt above. Otherwise, give your agent the [setup prompt](PROMPT.md) and this repository. To install the skill from a trusted checkout, place it at `~/.agents/skills/agent-ready`. For a fresh clone use the following command.

```sh
git clone https://github.com/reuben-roy/agent-ready.git ~/.agents/skills/agent-ready
```

The setup agent should preserve your work, install checks for the actual project, run them against real examples, and show you what still needs attention. A new installation requires a separate owner review. **Never ask the implementing agent to approve its own baseline.**

### Your first check

Ask the agent for one example you can recognize. For a website, name a button and what should happen after a click. Keep existing HTTP tests. The [browser setup](docs/journeys.md) adds a real interaction with a trace, a screenshot and a deliberate failure. An HTTP response alone cannot show that a button works.

Open `.checks/report.html` for the saved dashboard. Its switches prepare a command for review. For live controls, `scripts/check ci --ui` edits the registry and reruns checks. A green dashboard only describes that run. The [full gate](docs/gate.md) checks the committed version and produces the separate owner decision.

If a test gets weaker, the agent should [investigate and repair it](docs/gate.md#repair-a-weakened-test) before reporting success. You decide whether a changed expectation is intentional.

### When your agent says “done”

Give it this follow-up prompt.

> Check the exact change against my approved version. Show me what you tested, what broke, and what you couldn’t verify. For a bug fix, show the new test failing on the old version for the reason I reported, then passing on the fix.

You can describe an outcome in ordinary language, such as “A negative order quantity should cost zero.” The agent turns that example into a test. Check the example and the evidence yourself. For important changes, keep a separate test under your control.

### What to look for

Open `.checks/decision.html` after verification. It shows both commits, the request, changed files, evidence and anything that needs judgment. Its **Code quality** section distinguishes checks that passed, failed or never ran. A missing or outdated report is no proof of success.

| Decision | What to do |
| --- | --- |
| **Verified** | Review the evidence for the requested behavior before accepting this exact commit. |
| **Blocked** | Ask the agent to correct the failure and demonstrate the fix. |
| **Needs your decision** | Review changed expectations, sensitive files or lost tests. |
| **Unverified** | Ask for the missing test, evidence, platform or prerequisite. |
| **Setup checked** | Inspect the initial protections before choosing a baseline. |

A green result only covers the behaviors tested. In [50 small, reproducible model trials](benchmarks/README.md), existing tests missed nine incomplete implementations even with regression replay. Adding an independent test for the requested behavior caught those nine cases.

## Choose where checks run

| Setup | What it does |
| --- | --- |
| Local Git | Hooks give fast feedback. The installed CLI compares the committed change with a locally approved revision. No account, remote or Docker required. |
| Offline Docker | A disposable Linux container runs the gate or a single task with no external network, host checkout, credentials or Docker socket mounted. Bring a trusted image with the required dependencies. |
| GitHub Actions | The project pipeline runs checks on pull requests and uploads evidence. An owner can separately enable required checks. |
| Centrally managed GitHub workflow | An organization can require a workflow stored elsewhere, with a pinned tool revision and container image. Project edits cannot change that separate workflow. |

Local hooks can be bypassed by anyone with sufficient access. A project-owned workflow can itself be edited. Keep approvals, trusted tests, deployment permissions and the independent evaluator outside the implementing agent's control. See the [owner guide](docs/gate.md) and [isolation and hosted setup](docs/isolation.md).

## What gets checked

A passing test alone no longer qualifies a recognized project for setup. The gate checks for [required protections by project type](docs/gate.md#required-checks) and reports missing ones. The setup agent adapts them to the project.

- **Coding mistakes and dead code.** Node projects get strict TypeScript or checked JavaScript, ESLint, Prettier, Knip and a production build when one is defined. Python gets Ruff, BasedPyright and a source scan for unused private helpers, unreachable statements, empty tests and silently ignored errors. Both get import rules to keep test dependencies out of production code.
- **Evidence for a fix.** The agent can use `--prove-fix` to show a new regression test catching the actual bug on the old implementation. Application changes without fresh test expectations or other supported proof go to review on recognized projects.
- **Regression and tampering.** Detect edits to guards, skipped tests, removed fixtures, lost assertions, new suppressions and risky configuration changes. Replay changed tests from the approved version.
- **Whether tests still work.** Plant known violations and require the expected diagnostic and recovery. Compare discovered test names, challenge specified behavior and optionally generate mistakes on edited Python lines.
- **Whether the request works.** Run an independent owner test with `--acceptance`. [Journey drivers](docs/journeys.md) compare expected state transitions with observed browser, API, command or native app behavior. Replay the same generated sequence of actions to reproduce a failure. Keep fresh traces and screenshots.
- **Project health.** Check secrets, dependency boundaries, new baseline debt, comments, unsolicited Markdown, shell scripts and Actions workflows. [Stack presets](references/stacks.md) cover Node/TypeScript, Python, Swift, Go, Rust, JVM projects using Maven or Gradle, Ruby, CMake and Elixir. The agent adapts starter commands to the actual toolchain.
- **Feedback while coding.** Git hooks, Claude Code, Codex and Cursor can intercept risky shell commands or run checks before a turn ends. The [Codex](https://developers.openai.com/codex/hooks/) and [Cursor](https://cursor.com/docs/agent/hooks) integrations require host support and trust. Select `--harness codex`, `cursor`, `claude`, `agents`, `all` or `none`. Auto mode installs Claude and AGENTS guidance and detects existing Codex and Cursor directories.

## CLI setup

Use Python 3.9+ and Git. Install Gitleaks for secret scanning and ShellCheck and actionlint where applicable. The wrappers can use uvx for the latter two. Project-specific checks need their own toolchains.

From the target Git root, use the trusted installation outside that checkout.

```sh
agent_ready="$HOME/.agents/skills/agent-ready/bin/agent-ready"
"$agent_ready" init --with-configs
"$agent_ready" doctor
scripts/check --list
```

Use `--no-ci` to skip GitHub files, `--github` to generate them explicitly, `--offline` for bundled action pins or `--no-hooks` to keep Git hook installation separate. Re-running setup preserves existing registries and policies. Review suggested additions and merge them deliberately.

After configuring and committing the setup, verify it. The owner alone chooses the full reviewed commit ID.

```sh
"$agent_ready" gate --setup
"$agent_ready" approve FULL_REVIEWED_COMMIT_ID
```

After each committed change, verify from a clean checkout. The request labels the report. An acceptance test makes a requirement executable.

```sh
"$agent_ready" gate --request "Free shipping starts at 75" \
  --scope 'orders/*' --scope 'tests/*' --acceptance "$HOME/owner-tests/shipping.py"
```

For occasional checks use `gate --base TRUSTED_ANCESTOR` without saving an approval. Preview optional GitHub rules with `github-rules OWNER/REPO`. Setup never changes hosted permissions.

### Other installation options

From this repository, `uv tool install .` installs the CLI. To use npx locally, run `npm pack` and then `npx --package /absolute/path/agent-ready-0.3.0.tgz agent-ready list`. A source-only [Homebrew HEAD formula](Formula/agent-ready.rb) is included for a tap. These are local packaging options. No public registry release or tap is assumed. CLI packages do not register a skill with an agent.

### Daily commands

```sh
scripts/check commit                  # fast feedback
scripts/check                         # push checks
scripts/check ci --open               # full checks and live report
scripts/check --fix                   # configured autofixes and recheck
scripts/check --canary                # plant violations and verify recovery
scripts/check --ui                    # inspect evidence and edit rules locally
"$agent_ready" list
"$agent_ready" add boundary
"$agent_ready" add template:verify template:formal
"$agent_ready" add preset:ts harness:cursor
```

Changes in the rule editor are protected changes. The detailed `.checks/report.html` includes severity, rule output, artifacts and Mermaid diagrams. The separate owner decision is in `.checks/decision.html` and `.checks/decision.json`.

## Development

The [skill](SKILL.md) drives setup. [The CLI](bin/agent-ready) installs the [portable kit](kit/) and composes [presets](presets/) and [templates](templates/). Read the [roadmap](docs/roadmap.md) for scope and limitations.

```sh
./tests/lint
uvx --from actionlint-py==1.7.12.25 actionlint
python3 -m unittest discover -s tests -v
AGENT_READY_NODE=1 python3 -m unittest discover -s tests -p test_quality.py  # npm, Node and Gitleaks
./tests/packages
STACK=node python3 tests/stack_smoke.py  # also python, go and rust
docker build -t agent-ready:trial ci
AGENT_READY_TEST_IMAGE=agent-ready:trial python3 -m unittest discover -s tests -p test_sandbox.py
uv run --no-project --with playwright playwright install chromium --only-shell
AGENT_READY_BROWSER=1 uv run --no-project --with playwright python -m unittest discover -s tests -p test_journeys.py
```

Inspired by Lauren Tan's AI Engineer talk *All Code Is Slop (Except Mine)*. Licensed under [MIT](LICENSE).
