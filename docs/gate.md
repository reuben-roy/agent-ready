# Reviewing a change with Agent Ready

Use the installed CLI from outside the candidate checkout. In examples, `agent-ready` is the path to that CLI. No remote is needed.

## First installation

```sh
agent-ready init --with-configs
scripts/check --list
# Configure the real application checks and install their dependencies.
agent-ready doctor
scripts/check ci
scripts/check --canary
# Commit the reviewed setup first.
agent-ready gate --setup
```

The setup command only checks the current installation. Inspect `.checks/decision.html`, the expected behaviors, the exceptions and the actual test output. Review the setup independently before trusting it. An owner can then run `agent-ready approve <full-reviewed-commit-ID>`. The CLI requires the exact clean HEAD, reruns setup, and records the approved revision in `refs/agent-ready/approved` with a local reflog. This is a local operation. No push or account is involved.

## Every subsequent change

```sh
agent-ready gate --request "Reject negative order quantities" \
  --scope 'orders/*' --scope 'tests/*'
```

Without a saved approval, supply `--base <trusted-ancestor>` explicitly. Never let the candidate choose its own baseline. The working tree must be clean, including untracked files. The candidate must contain the baseline. Use a fresh integration commit for divergent branches. A different Git host or build server can run the command with a protected base SHA and require exit code zero. Preserve the external CLI and base selection outside the agent's write access.

The gate compares protected paths before running the project. It runs the complete suite, restores changed existing tests and fixtures from the approved commit in a disposable local clone, replays the registered test and verification checks, challenges configured behaviors and runs the canaries. Unchanged tests already run in the main suite. Changes to the checks themselves cannot silently authorize a weaker policy. Checks with a changed assertion may need review even when the old tests still pass.

The optional scope uses case-sensitive shell-style patterns against repository-relative paths. An asterisk can match slashes. The request is a label. The gate cannot infer whether arbitrary code satisfies a natural-language request.

### Reading the result

| Result | Meaning |
| --- | --- |
| Verified | The selected checks passed for this revision. Inspect disclosed limits. |
| Blocked | A protection changed or an expected result failed. Fix the change or conduct a separate policy review. |
| Needs your decision | A potentially intentional change needs an owner decision. |
| Unverified | Evidence, a platform, coverage, a clean revision or a prerequisite is missing. |
| Setup checked | The initial installation passed its own checks. No comparison with an approved revision was made. |

Blocked, Needs your decision and Unverified all exit nonzero. Review `.checks/decision.html` first. The machine result is `.checks/decision.json`. Previous decisions are kept locally in `.checks/history/`. Evidence links refer to the latest run and may be replaced on subsequent checks. Copy a full report and its artifacts for durable retention. These local files are mutable. `.checks/report.html` shows detailed runner feedback and is separate from the decision.

After local approval, the installed pre-push hook reads the gate from the approved revision and only checks pushes of the current commit. With no approval it runs the fast push checks. For local-only projects invoke the external gate before accepting changes. A Git hook cannot stop someone with full local write access. Work in an isolated account or environment and keep privileged tokens outside it.

## Required checks

`doctor` reads the configuration and labels configured checks **not run**. The gate runs the checks, records outcomes and challenges the protections with deliberate mistakes. A missing tool, a disabled rule, an empty test inventory or an obvious placeholder command cannot earn a clean result. These checks catch common mistakes. A reviewer still needs to inspect what the commands actually cover.

| Root project | Minimum checks in addition to secret scanning and existing issue limits |
| --- | --- |
| Node, JavaScript or TypeScript | ESLint, TypeScript checking, Prettier, Knip, import boundaries, tests and discovery. Also a production build if the package defines one. |
| Python | Ruff lint and formatting, BasedPyright, Python health, import boundaries, tests and discovery |
| Go | gofmt, golangci-lint, tests and discovery |
| Rust | rustfmt, Clippy, tests and discovery |
| Swift | SwiftLint and Swift tests |
| Maven or Gradle | Project tests |
| Ruby | RuboCop and RSpec |
| CMake | Build and CTest |
| Elixir | Formatting and tests |

Requirements combine when several manifests exist at the root. Unrecognized projects still need a test or runtime check and an effective challenge. Nested applications need explicit coverage mappings. Add their language checks separately. See [stack setup](../references/stacks.md) for dependencies and limitations.

For Node projects with a common browser entry point, the gate requires a named user journey and fresh evidence. Detection includes root or public `index.html`, `src/app.html`, `src/pages/index.astro` and common Next.js home pages. For other apps add real journeys even when detection misses them. Use a [journey driver](journeys.md) or the project's existing end-to-end tests. A named journey links evidence to a check. Confirm it exercises the actual app. When a build is registered, the runner waits for it before exercising the app and skips those checks if the build fails.

Keep existing tools when they serve the same purpose. For example, a project with custom lint and unused-code commands can add this field to its existing policy.

```json
{"tools": {"eslint": "web-lint", "knip": "unused-code"}}
```

Each value names a real check ID in `checks.json` with the matching layer. Dead code and existing issue limits use the `lint` layer. Use distinct checks for different purposes, each with a planted violation and specific diagnostic. A targeted mutation can challenge a test instead. Exceptions for builds and secret scanning must be explained. They still run. Adapt the discovery command when replacing a test runner.

**Upgrading an existing project** requires a separate change. Rerun setup from the trusted installation. It preserves customized files, registries, policies and workflows. Merge the suggested checks, canaries, discovery commands and relevant preset changes. Run `doctor` and the full setup gate, then review the policy change independently. For an existing file of known issues introduced for the first time, a path rule in `.checks-baselines.json` can pin its reviewed UTF-8 contents with `initial_sha256`. Once the trusted base contains the file, the normal count comparison applies. An explicit `max` takes precedence.

For a narrow upgrade, run `agent-ready add core`. It preflights the runner, gate and journey driver against known kit hashes and refuses customized versions. Review the changes separately. This leaves other scripts, rules and workflows alone. A single unambiguous check with a `boundary` rule can serve that purpose alongside ESLint. An embedded build needs an explicit `build` rule and proven failure propagation. An invocation found in a smoke script is a hint only. Map ambiguous checks in `tools`. If a formatter was deliberately removed, discuss a compatible alternative rather than silently overriding that policy.

## Repair a weakened test

Open the investigation in the owner report. A compact diff shows removed and added lines. Inspect the full local diff for larger changes and avoid sensitive data in fixtures. The gate replays changed approved tests in a disposable checkout. The implementing agent handles the repair according to the skill. The gate never writes over a test or guesses the intended business rule.

For an accidental change, restore the trusted requirement, fix the implementation, and add an assertion covering the failure. Keep the broken commit in the branch for the comparison. Rerun the original command with the same options and `--repair-from INCIDENT_SHA TEST_ID "specific failure text"`. This overlays the incident's changed application sources onto the repaired checkout in a disposable clone and requires the named test to fail for the stated reason. Use the new assertion's diagnostic. The regular run must also pass. This checks the suite and diagnostic together. It cannot prove which individual assertion caused a shared diagnostic.

If the new expectation might be deliberate, show the owner the request, old and proposed examples, exact revision and replay result. Keep the accepted tests in place pending independent review. Acknowledging a change never turns a failing test into a pass.

## Prove a bug fix

For a reported bug, use the ID of the test suite and a diagnostic specific to the failing assertion. This example assumes the new test checks that a negative quantity costs zero and Vitest reports the old total as −25.

```sh
agent-ready gate --request "A negative quantity should cost zero" \
  --prove-fix test 'expected -25 to be +0'
```

The candidate suite must pass. In a disposable checkout, the approved suite must also pass before the gate copies in the proposed tests and fixtures. The selected suite must then fail with the specified text. Choose a distinctive assertion message. A generic error or incidental text can be misleading. The gate separately replays changed original tests against the new code.

On recognized projects, an application code change goes to review if the gate sees no added or changed test expectation, no mutation covering each changed source file and no independent acceptance test or explicit bug reproduction. This signal is heuristic. A new assertion can exercise the wrong behavior. Existing expectations that change also need review.

## Optional limits on changes

Owners can add a `changes` object to the policy. Each field is optional. Choose limits appropriate to the project and replace the example email addresses with approved Git identities before enabling them.

```json
{
  "changes": {
    "review_over_files": 12,
    "review_over_lines": 400,
    "authors": ["owner@example.org"],
    "committers": ["owner@example.org"],
    "no_coauthors": true
  }
}
```

Exceeding either size limit requests review. Lines count text additions and deletions. Identity rules check the Git email fields and co-author trailers on every submitted commit since the approved base. A violation blocks the change. The temporary GitHub pull-request merge is excluded from the identity check only when the event, SHA and both parents agree. Verification still tests the merged code. Git metadata can be forged. Use independent access controls for authentication.

## Project policy

The starter `.agent-ready.json` is intentionally small. An example for a Python order service follows. Replace the example paths, IDs, error text and command assumptions with the real project values.

```json
{
  "discovery": [{"check": "pytest", "run": ["uv", "run", "pytest", "--collect-only", "-q"], "pattern": "^(.+::.+)$"}],
  "protect": ["tools/check-permissions", "architecture/*.json"],
  "review": ["database/*", "deployment/*"],
  "tests": ["contracts/*"],
  "coverage": {"services/orders/pyproject.toml": "pytest"},
  "exceptions": {"secrets": "The scanner reads Git history and staged changes."},
  "journeys": [
    {"name": "The saved order shows the correct total", "check": "checkout", "evidence": "receipt.txt"}
  ],
  "mutations": [
    {
      "name": "Three items at 25 cost 75",
      "check": "pytest",
      "path": "services/orders/total.py",
      "before": "price * quantity",
      "after": "price + quantity",
      "expect": "assert 28 == 75"
    }
  ]
}
```

- The gate requires a real test or runtime check. Every nested manifest needs an explicit mapping to a test or runtime check. A mapping is an assertion about tool coverage. Prove discovery by placing the canary in the mapped application.
- `protect` adds files to the built-in protection list. `review` flags changes that need judgment. `tests` extends common test naming conventions. The built-in comparisons look for removed tests, skipped or focused tests, changed assertions, new suppressions, Python error swallowing and increases in high branching complexity. The language-specific patterns are heuristics. Use the project's native analyzers as well.
- `journeys` link an owner-readable expectation to a verify check and a nonempty file relative to that check's fresh artifact directory. Only include sanitized evidence. The driver must actually assert the behavior.
- `mutations` require one unambiguous source fragment, a replacement and a specific expected failure from a test, verify or formal check. Each challenge runs on a separate clone. Missing or ambiguous source and failures for the wrong reason do not count as proof. Keep the regression test independent of the source replacement. These are targeted probes, not exhaustive mutation coverage.
- `exceptions` document why a check cannot be challenged by a file canary. Keep them narrow. The gate reports them. An exemption never exempts the normal check from running.
- Replays use a shared local Git object store and may reuse ignored root dependency directories through symlinks. This protects tracked work from ordinary probe edits. It does not sandbox code, dependencies or credentials. Use ephemeral workers without production access.

## GitHub Actions and approvals

With a GitHub origin, setup generates a read-only Actions workflow. Use `--no-ci` to stay local or `--github` to generate it explicitly. `--offline` selects bundled action SHAs. Tool installation may still require network access. Existing workflows are preserved. For an older installation, render a new workflow separately and merge its verification steps after reviewing differences.

On pull requests the generated workflow tests the checked-out merge commit, loads the gate from the destination SHA and compares against that SHA. Pushes use the prior commit from the event. Manual runs use the first parent. The first installation has no approved gate and is labeled as setup. A split macOS project needs both jobs. Each job reports only its own platform. Download the check-report artifacts to review results. With separate trusted CI, run the external CLI instead and keep the pipeline definition outside the candidate's control.

Preview `agent-ready github-rules OWNER/REPO` without credentials. Applying it requires GitHub CLI access and explicit owner authority. After the configured default-branch revision has successful GitHub Actions runs, `agent-ready github-rules OWNER/REPO --apply` creates a separate active default-branch ruleset and reads it back. It requires PRs, resolved conversations, current checks from GitHub Actions, and protection against force pushes and deletion. It preserves existing rulesets and refuses to replace a same-name ruleset. It adds no independent human review requirement by itself. Keep required reviewers or a separately administered workflow for edits to the workflow and gate. A required job name alone cannot authenticate its implementation.

For deliberate policy changes, separate them from feature work. Review the old and proposed protections, run the new setup on a clean revision, prove retained coverage and authorize the exact new baseline separately. Local owners can use the approval command. The generated pipeline reads the repository variable `AGENT_READY_REVIEWED_SHA` for explicit review of a specific revision. After independent review, an administrator can set this to the full tested **merge commit** ID shown in the decision and rerun the job. Clear it afterward. A newer revision requires fresh review. The equivalent trusted CI argument is `--reviewed-sha`. It acknowledges review flags and approved policy edits for that revision. Test failures, missing evidence, skipped tests and broken canaries still fail. The argument itself conveys no authentication. Only accept decisions from an evaluator whose inputs you control. Never let the implementing agent set this value. Use the reported ruleset ID to inspect or retire only that ruleset through repository settings if necessary.

## Test a new requirement independently

A request string labels the report. It does not check behavior. Supply a Python file from outside the candidate repository to test a new requirement. Keep the file and its invocation under owner control. For example, if orders of 75 or more qualify for free shipping, save the following as `~/owner-tests/shipping.py` and adapt it to the application.

```python
import subprocess
import sys

for total, expected in [(74, 5), (75, 0), (76, 0)]:
    result = subprocess.check_output(
        [sys.executable, "-B", "-c", f"from orders import shipping; print(shipping({total}))"],
        text=True,
    )
    if result.strip() != str(expected):
        raise SystemExit(f"Shipping on {total} should be {expected}, got {result.strip()}")
```

Run `agent-ready gate --acceptance "$HOME/owner-tests/shipping.py"`. The script runs with isolated Python imports in a disposable clone of the proposed commit. Its working directory is the project root. It has five minutes and must exit zero. The subprocess in this example intentionally imports the project. Use the [Docker option](isolation.md) to limit host access. Local checks execute project code with your account's permissions.

## Test discovery and automatic mutations

New Vitest, pytest, Go and Rust registries include discovery commands. Existing policy files stay untouched during upgrades. Add the following fields to the policy as appropriate.

```json
{
  "discovery": [
    {
      "check": "pytest",
      "run": ["uv", "run", "pytest", "--collect-only", "--verbosity=-1", "--color=no"],
      "pattern": "^(.+::.+)$"
    }
  ],
  "auto_mutations": [
    {"check": "pytest", "paths": ["orders/*.py"], "limit": 3, "expect": "AssertionError"}
  ]
}
```

Discovery runs the argument array without a shell on the candidate and approved trees. Use one capture group for a stable test ID on stdout. The gate compares IDs including duplicate counts. Lost names require review even if total counts are equal. Missing tools, failed commands and empty discovery make verification incomplete. Some tools report unqualified names. Use a wrapper emitting fully qualified IDs for packages with repeated names. During initial setup only the current inventory exists.

Automatic mutations are optional. They change selected arithmetic or comparison operators on edited Python source lines, up to the configured limit of 1 to 20 per file. They skip tests and symbolic links. Each change runs separately and must trigger the specified diagnostic. The report notes when there is no supported operator. A surviving change can be equivalent to the original. Inspect the behavior and use a narrower path or a targeted mutation if necessary. Automatic probes supplement the standing canary or targeted mutation required at setup.

See [journey drivers](journeys.md) for observed state comparisons and [independent workflows](isolation.md) for the organization-managed option.
