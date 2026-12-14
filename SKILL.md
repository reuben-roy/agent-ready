---
name: agent-ready
description: Install or update local Git protections, optional GitHub Actions, behavior tests, independent regression checks and a plain-language owner report for a project.
---

# Agent Ready

Use this skill in the target project. The user can invoke it with `$agent-ready`. Throughout this guide, `agent-ready` means the absolute path to `bin/agent-ready` in this skill's **trusted installation outside the project**. Run commands from the target Git root. Read [the gate guide](docs/gate.md) before setting policy.

The goal is to preserve what the owner expects their software to do. Work autonomously on reversible setup. Never grant your own approvals, publish changes without authorization, use production data, or replace repository permissions. Preserve unrelated work and required checks. If a prerequisite is unavailable, finish the independent work and report the gap.

## 1. Survey before editing

- Inspect Git status, branches and remotes. Isolate existing edits. For an empty project, establish a real example and a passing test in the requested stack.
- Inventory applications, nested packages, entry points, production surfaces, hook managers, tests, CI jobs, lint settings, baseline files, instructions and existing permissions. Record current failures before adding checks.
- Identify critical user journeys, data invariants and actions requiring approval. Distinguish owner requirements from behavior inferred from code. Establish a baseline against real fixtures.

## 2. Install once

Run `agent-ready init --with-configs`. With a GitHub origin this also generates an Actions pipeline. With local Git or another host it stays local. Honor a local-only request with `--no-ci`. Use `--offline` for bundled action pins, `--no-hooks` with a custom hook manager and `--harness` for a specific integration. No remote or GitHub login is needed for local verification.

Use the appropriate harness for the current agent, including `--harness codex` or `--harness cursor` on first installation. Review any generated native hook commands with the owner before enabling trust. Never claim that a host has loaded hooks based only on files being present.

Read every note. Preserve custom files. When a hook manager already exists, integrate `scripts/check commit --staged` and the pre-push behavior without replacing the manager. Keep CI, build and release jobs in place until equivalent execution has been demonstrated. Retain original policy documentation and owner instructions.

During upgrades compare the installed runner, gate and driver to the trusted kit. If custom files block a full init, use `agent-ready add core` only after reviewing the core diff. Preserve custom scripts, registries, policies and workflows. A missing baseline is an owner action. Never silently reintroduce a rejected formatter or count a build inside a wrapper without proving a failing build stops it.

## 3. Make protections real

- Read [stack guidance](references/stacks.md). Install pinned dependencies and merge relevant settings into the project's real configs. Select the correct source roots, package manager, test framework and platform. Remove inappropriate starter assumptions before the first approval. Retain every pre-existing protection.
- Configure `checks.json` with actual checks. Use the fast commit tier for immediate feedback, push for more expensive checks and ci for the complete suite. Every check has one or more rule sentences written for the owner. Each canary needs an unused path in the real tool's scope, failing content and a specific expected diagnostic.
- Identify trust boundaries. Prefer changing a design that permits a mistake, then use types, compiler or lint enforcement, regression tests and judgment-only guidance. Node and Python start with import restrictions. Match them to actual source roots, exercise each important boundary, and use `agent-ready add boundary` elsewhere.
- Check the [required protections](docs/gate.md#required-checks). Wire in a real formatter, strict lint and type checks, dead-code analysis and production build where applicable. Confirm source roots include the changed files. Investigate unused exports and dynamic entry points before deleting anything. Give each recurring project mistake its own enforceable rule or regression test and show a failing example.
- Register every application test suite, including nested manifests via `coverage` in `.agent-ready.json`. Mark nonstandard test paths and sensitive files. Include custom verification scripts and configuration in `protect`. Include dependency, migration and release-sensitive paths in `review`.
- For existing debt, record the measured baseline and demonstrate the next violation fails. Never increase an accepted limit silently. Do not disable checks to obtain a pass.

## 4. Exercise behavior

Read [verification guidance](references/verification.md). For each important outcome, include a happy path and a damaging failure or boundary condition. Link owner corrections to a durable test. For a UI, CLI, API or worker, drive the actual application with isolated state. Re-read saved changes after restart where appropriate. Run existing click-through suites on their supported platform. Capture fresh, non-sensitive evidence under `CHECK_ARTIFACTS_DIR` and register named journeys.

Use the [journey drivers](docs/journeys.md) to compare observed states to the expected transitions. Protect the driver inputs. Verify rejection paths as well as successful ones. Confirm native test discovery returns actual names and configure `discovery` for other suites. Add an invariant or property test for calculations and conversions, and compare with a trusted implementation where available. For stateful apps, exercise repeated events with a reproducible seed, preserve the failing trace and turn it into a regression test. On Python projects, use bounded `auto_mutations` on high-impact source files where appropriate.

Use `agent-ready add template:verify` if needed. Configure its driver and replace examples. For costly state machines, concurrency or retries use `agent-ready add template:formal` when appropriate. Replace the sample, provision the verifier and test real transitions against the model. A diagram alone cannot establish behavior.

Add a targeted `mutations` entry for high-impact logic. The gate runs each deliberate error in a disposable checkout. Only document a genuine canary exception with a specific reason. Surface each exception to the owner. Keep inference-based requirements visible for review.

For every interactive website, retain HTTP and export checks. Identify the most important action with the owner. Reuse real browser tests, or configure `scripts/verify-browser.json` against disposable local data using the [browser setup](docs/journeys.md). Register the check and evidence, provision both local and CI browsers and prove a broken interaction fails for the intended reason before showing recovery. A named HTTP journey cannot substitute for this. Report missing tools, inaccessible UI and absent evidence as unverified.

## 5. Prove the installation

1. Run `scripts/check --list`, `agent-ready doctor`, `scripts/check ci` and `scripts/check --canary`. Resolve tool or discovery failures. A skipped platform needs a separate run.
2. Test the actual pre-commit hook with a temporary staged violation. Confirm rejection for the right reason, then clean up only the probe. For each installed shell guard, confirm a synthetic `git commit --no-verify` payload is blocked.
3. Commit only the intended setup on a dedicated branch. Run `agent-ready gate --setup` from a clean checkout. This checks the installation. It does not authorize a baseline. For an existing approved installation run the ordinary gate against the approved revision too. Explain any proposed protection changes separately.
4. Show the owner the exact setup SHA and `.checks/decision.html`. Lead with the actual outcome in the owner’s words, the evidence and the decision they need to make. Explain missing tests, unverified user actions, exceptions, dependencies and any platform left unchecked. Never present `doctor` as proof of successful execution. Leave the initial approval to the owner, who can run `agent-ready approve <full-reviewed-SHA>`. A project without a remote can stop here.

## 6. Optional GitHub pipeline

For authorized GitHub publishing, push the setup branch and open a PR. Inspect all required platform jobs on the actual candidate. Confirm the generated workflow runs the approved gate and uploads the decision. Retain existing protections and require independent review for workflow changes. Do not run untrusted contributions on privileged personal runners.

For stronger separation, show the owner the [independent workflow and sandbox](docs/isolation.md). A rendered template is not deployed enforcement.

Preview `agent-ready github-rules OWNER/REPO`. Only with explicit owner authorization, after setup is on the default branch and its Actions jobs passed, use `--apply` from that reviewed revision. If unavailable, report that GitHub enforcement remains unverified. Never use a replacement branch-protection PUT. Keep local verification available.

## 7. Subsequent changes

Turn new requirements into concrete examples with boundary cases. For bug fixes add a failing regression test and run the gate with `--prove-fix TEST_ID "specific failure text"`. Check the failure matches the reported bug. Explain any case you cannot reproduce. Run any owner-supplied external acceptance test with `--acceptance`. Keep it outside the repository and never alter it to get a pass. If no independent example is available, disclose which requirements have only agent-written tests.

When a gate raises a test investigation, handle it during this task. Compare the approved and proposed expectations with the request and inspect the replay. If the change was accidental, restore only the missing assertions, retain unrelated edits, fix the implementation and add a permanent regression. On the clean repaired commit automatically rerun the original gate with the same trusted base and options plus `--repair-from INCIDENT_SHA TEST_ID "specific assertion failure"`. Confirm the regression rejects the incident and passes after the fix. Repeat if the defect persists. For an unclear or intentional expectation change, stop and show both behaviors and the replay to the owner for a separate decision. Do not change the accepted test, supply a review override or record approval yourself.

Run `agent-ready gate --request "the owner's request"` after committing. Use a trusted `--base` when no local approval exists. Supply repeatable `--scope` globs when the owner has specified the allowed areas. Compare the changed files to the request, review evidence, and report the decision for that exact commit. Explain any surprises or permissions needed. Never substitute a setup run, a partial check or a new self-selected baseline for a failed gate.
