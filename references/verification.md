# Runtime and Formal Verification

This guide covers the `verify` and `formal` check layers self-containedly, without requiring external tools or skill packs. Optional external `pstack` skills (`create-verification-skill`, `create-formal-verification-skill`, `statechart`) can accelerate scaffolding if already installed, but are never required.

For acceptance, see [the gate guide](../docs/gate.md). The runtime template requires `VERIFY_SMOKE_CMD` and fresh evidence. Configure the driver in the registered command so both local and hosted checks use it. The formal template requires a project-specific model and a working verifier.

Starter templates live in `templates/verify/` (`agent-ready add template:verify`) and `templates/formal/` (`agent-ready add template:formal`).

---

## 1. Runtime verification (`verify` layer)

Use the `verify` layer whenever people or callers interact with the repository through a real surface: web UI, desktop/mobile app, CLI/TUI, HTTP/RPC API, or background worker. Pure libraries with no interactive or I/O surface cover this layer with unit and property-based tests.

### Step 1: Interview the repository

Before writing scripts, answer five concrete questions from the codebase:

1. **Surface:** What does a user or caller actually touch (browser DOM, Electron/Tauri window, iOS/Android simulator, CLI stdout/exit code, HTTP server)?
2. **Launch:** What single command builds and starts the surface cleanly in a fresh environment (ports, fixtures, env vars)?
3. **Drive:** How can an agent trigger real end-to-end flows headlessly without brittle sleeps (CLI invocations, Playwright/headless browser actions, API calls, tmux/pty)?
4. **Observe:** What proves a flow succeeded (exit codes, response payloads, DOM/accessibility assertions, rendered `.png`/`.webp` screenshots, `.mp4`/`.webm` recordings, structured logs)?
5. **Isolate:** How do repeated runs avoid colliding with developer state (temp `HOME` / data dir, ephemeral ports, test database, cleanup traps)?

### Step 2: Seed the Feature Map (`docs/feature-map.md`)

Start from `templates/verify/docs/feature-map.md` and map every critical user flow:

| Feature | Entry Point | How to Drive | Observable Proof & Artifact |
| --- | --- | --- | --- |
| Primary flow | Route, screen, or CLI subcommand | Exact headless command or selector sequence | Expected assertion + artifact written to `$CHECK_ARTIFACTS_DIR` |

Keep `docs/feature-map.md` current whenever features or entry points change, and document any setup gotchas (seed fixtures, required env vars, port isolation) so agents do not rediscover them.

### Step 3: Build a minimal reusable driver

Give agents one thin, testable CLI or script (for example `scripts/verify-smoke`, seeded from `templates/verify/scripts/verify-smoke`) instead of ad-hoc multi-step shell snippets:

- Keep commands composable (`smoke`, `screenshot <path>`, `snapshot`) so agents spend minimal tokens driving the surface.
- Write visual and trace evidence (`.png`, `.webp`, `.mp4`, `.webm`, `.txt`) into `${CHECK_ARTIFACTS_DIR:-.checks/artifacts/<check_id>}` so `scripts/check` embeds previews directly in `.checks/report.html`.
- Register the headless smoke run in `checks.json` with `"layer": "verify"` and `"tier": "ci"`.

### Step 4: Prove end-to-end and clean up without deleting evidence

1. **Prove it bites:** Verify the smoke check fails when a mapped feature regresses or `docs/feature-map.md` is missing, and passes when restored.
2. **Clean up processes, not evidence:** Use `trap` handlers in your driver to terminate child servers, remove temp directories, and release ports on exit—never delete `$CHECK_ARTIFACTS_DIR`, because `scripts/check` clears stale artifacts before each run and needs the current run's artifacts for `.checks/report.html`.

---

## 2. Formal verification (`formal` layer)

Use the `formal` layer when bugs carry high blast radius and unit tests struggle to cover every interleaving or edge case. For stateless CRUD endpoints or thin wrappers, leave `formal` empty and state why in your summary.

### Step 1: Pick high-cost invariants

Target modules with:

- Explicit or implicit **state machines** (lifecycle transitions, workflow steps, UI/connection states).
- **Concurrency and races** (locks, queues, worker coordination, out-of-order callbacks).
- **Retries, idempotency, and distributed sync** (offline/online reconciliation, deduplication, crash recovery).
- **Parsers, serializers, and core scheduling/layout math** (round-trip invariants, bounds, conservation laws).

### Step 2: Choose the right tool

| Problem shape | Tool | Pass criterion in `checks.json` (`layer: "formal"`, `tier: "ci"`) |
| --- | --- | --- |
| State machines, concurrency, protocols, retries | **TLA+** (`tlc`) | `tlc -config formal/<Model>.cfg formal/<Model>.tla` explores reachable states with zero invariant/deadlock violations |
| Algebraic, layout, scheduling, parser proofs | **Lean 4** (`lake build`) | `lake build` compiles with zero `sorry`s |
| Rust unsafe/bounds/panic-freedom proofs | **Kani** (`cargo kani`) | All proof harnesses pass without counterexamples |
| Python contracts and state machines | **CrossHair** / **Hypothesis** | Symbolic / stateful property checks pass across generated traces |

Starter TLA+ files live in `templates/formal/formal/Model.tla`, `templates/formal/formal/Model.cfg`, and `templates/formal/scripts/verify-formal`.

### Step 3: Keep specs true to the code

- Model the real states, guards, and failure transitions present in the implementation—never simplify away retries, partial failures, or concurrent steps just to make the model pass.
- Reference the exact source symbols and file paths next to the model's actions/states in `formal/` docs or spec headers so model and code stay aligned when either changes.

Add an implementation test that feeds the same actions to the actual application and the model, then compares the observable transitions and outcomes. Preserve any mismatches as regression cases.

### Step 4: Prove every spec fails on a broken variant

Every formal spec must have a verified failure case (a canary or mutation check):

1. Introduce a deliberate bug (drop a guard, invert a condition, violate a type/safety invariant, or insert a `sorry` in Lean).
2. Confirm the verifier (`tlc`, `lake build`, `cargo kani`, etc.) fails loudly and produces a counterexample or error.
3. Revert the deliberate mutation and confirm the check returns green.

### Step 5: Keep findings as findings

When a formal check uncovers a counterexample in real code, **never** weaken the invariant, restrict the state space to hide the bug, or disable the check to make CI green. Keep the finding open until the underlying implementation (or a genuinely inaccurate model assumption) is fixed.

### Step 6: Export Mermaid `.mmd` statecharts

Emit a Mermaid `stateDiagram-v2` (`.mmd`) diagram representing the modeled states and transitions into `$CHECK_ARTIFACTS_DIR` (for example `$CHECK_ARTIFACTS_DIR/statechart.mmd`). `scripts/check` includes `.mmd` artifacts in `.checks/report.html` so reviewers can inspect the verified state machine visually alongside the check result.
