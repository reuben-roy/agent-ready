# Stack configuration

`agent-ready init` writes the registry entries and CI steps. This file holds what init cannot decide: the tool configs that make each check strict. Ready-to-edit starter configs live in `presets/` (`ts`, `python`, `go`, `rust`, `swift`, `jvm`, `ruby`, `cmake`, `elixir`, `universal`). Run `agent-ready init --with-configs` to copy matching configs during setup, or install one directly with `agent-ready add preset:<stack>` (for example `agent-ready add preset:ts` or `agent-ready add preset:universal`). Install every tool as a pinned dev dependency so local runs and CI use the same version.

## Additional build systems

- Maven and Gradle use `preset:jvm`. Prefer the project wrapper. The starter assumes JUnit 5. Confirm the actual Java or Kotlin test source set, JDK and test engine. Merge the Maven compiler fragment or apply the Kotlin DSL script. Enable Kotlin warnings as errors in the project compiler settings.
- Ruby uses `preset:ruby`. Pin Bundler, RuboCop and RSpec. Substitute the real test task and a matching canary for Minitest projects.
- CMake uses `preset:cmake`. Use CMake 3.24+ for compiler warnings as errors and configure clang-tidy in the build. CTest runs in a temporary build directory and rejects empty discovery. Supply a targeted mutation of real compiled code for `ctest` before approving setup.
- Elixir uses `preset:elixir`. Configure OTP, Elixir and Hex before dependency installation in CI. Confirm formatter inputs and ExUnit test paths.

## TypeScript and JavaScript

Starter configs: `presets/ts/tsconfig.json`, `presets/ts/eslint.config.js`, `presets/ts/.prettierrc.json`, `presets/ts/knip.json`.

Install: `typescript eslint @eslint/js typescript-eslint @eslint-community/eslint-plugin-eslint-comments prettier knip vitest` as dev dependencies.

`tsconfig.json` for a library or bundled app. A Node service uses `"module": "NodeNext"`, `"moduleResolution": "NodeNext"` and `"types": ["node"]`.

The [TypeScript preset](../presets/ts/tsconfig.json) enables strict checking, JavaScript checking, unused locals and parameters, return paths and unreachable code detection. Adjust the source roots, framework types and JSX settings. The [ESLint preset](../presets/ts/eslint.config.js) uses typed rules, rejects empty blocks, unreachable code, duplicate imports and accidental promise executor returns. The starter check fails on warnings. Use ESM syntax with a module package or an appropriate config extension.

Set the test script to `vitest run` for Vitest and verify `node_modules/.bin/vitest list` returns the real test names. For other runners replace the test canary and discovery command. For pnpm, set `packageManager` in `package.json`. If a build script exists, the full gate runs it after the initial checks and before runtime verification. Ignore generated build output in Git and exclude it from source analysis.

Configure the formatter and give it an explicit script such as `"format": "prettier --check src"` so dependency analysis sees its use. Adapt [Knip entry points](../presets/ts/knip.json) for app routes, workers, generated modules and public exports. Confirm an unused file in the real source tree fails. Do not auto-delete flagged files.

Banned APIs: `no-restricted-imports` and `no-restricted-syntax` entries whose `message` names the root-cause replacement (ban high-nuance footguns like `useEffect` in product code and imperative timer workarounds like `setTimeout`/`requestAnimationFrame` outside framework/scheduler modules):

```js
"no-restricted-syntax": [
  "error",
  {
    selector: "CallExpression[callee.name='useEffect']",
    message: "useEffect is reserved for src/framework. Derive state during render or use the hooks in src/framework/effects.ts.",
  },
  {
    selector: "CallExpression[callee.name=/^(setTimeout|requestAnimationFrame|requestIdleCallback)$/]",
    message: "Imperative timer workarounds cause GC jank and races. Fix the state/event flow or use src/framework/schedule.ts.",
  },
],
```

Boundaries (directory-structure-as-context): mirror runtime/trust boundaries directly in folder names (`src/client/` vs `src/server/`, `src/main/` vs `src/renderer/`, `src/domain/` vs `src/infra/`). Enforce them with `scripts/checks/boundary` (configured in `.checks-boundaries.json`), ESLint `no-restricted-imports` with a message naming the allowed path (layer `boundary`), or `dependency-cruiser` (`depcruise src --config .dependency-cruiser.cjs`) whose `forbidden` rules carry a `comment` naming the allowed path. For example, a browser library bans Node builtins under `src/` with `paths` built from `node:module`'s `builtinModules` (bare and `node:` forms) or bans `node:` / `fs` / `child_process` imports in browser/renderer folders via `.checks-boundaries.json`.

## Python

Starter config: `presets/python/pyproject.checks.toml` (merge into `pyproject.toml`).

Install `uv add --dev ruff basedpyright pytest`. The bundled `python-health` check scans Python syntax trees and flags likely unused top-level private helpers, unreachable statements after a direct exit, empty tests and silent handlers. Decorated helpers are excluded. Shared names and dynamic uses can mislead it. Check findings before removing code. Adapt the starter boundary rules and add `import-linter` for project-specific contracts.

`pyproject.toml`:

```toml
[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "UP", "SIM", "C4", "PIE", "RET", "PTH", "PGH", "RUF", "PL", "BLE", "ERA", "TID", "S"]
ignore = ["PLR2004", "S101"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S", "PLR"]

[tool.ruff.lint.flake8-tidy-imports.banned-api]
"requests.get".msg = "Use app.http.client so calls get timeouts and retries."

[tool.basedpyright]
typeCheckingMode = "strict"
reportUnnecessaryTypeIgnoreComment = "error"
```

`PGH003`/`PGH004` reject blanket `# type: ignore` and `# noqa`. `BLE001` bans blanket `except Exception`. `ERA` rejects commented-out code. `TID251` carries banned-API messages (ban raw `requests`, `subprocess` without wrapper, or unsafe helpers with a message pointing to the project's safe wrapper).

Boundaries: mirror domain/infra and runtime boundaries in package directories and enforce them with `[tool.importlinter]` contracts (`layers`, `forbidden`, `independence`), run as `uv run lint-imports` in layer `boundary`.

## Swift

Starter config: `presets/swift/.swiftlint.yml`.

`.swiftlint.yml`:

```yaml
strict: true
opt_in_rules:
  - force_unwrapping
  - implicitly_unwrapped_optional
  - fatal_error_message
  - first_where
  - contains_over_first_not_nil
  - empty_count
  - sorted_first_last
  - redundant_nil_coalescing
  - toggle_bool
excluded:
  - .build
  - vendor
custom_rules:
  example_banned_api:
    regex: 'defaultScrollAnchor\(\.center\)'
    message: "defaultScrollAnchor(.center) moves click targets on macOS 14/15. Centre the card the way SignInView does."
    severity: error
```

Build settings: `SWIFT_TREAT_WARNINGS_AS_ERRORS = YES` and Swift 6 language mode (`SWIFT_STRICT_CONCURRENCY = complete`). Xcode projects add a check such as `xcodebuild test -scheme <App> -destination 'platform=macOS' -quiet` with `"platform": "macos"` and `"tier": "ci"`.

Boundaries: separate SwiftPM targets. The compiler enforces target dependencies.

## Go and Rust

Starter configs: `presets/go/.golangci.yml`, `presets/rust/clippy.toml`, `presets/rust/Cargo.lints.toml`.

`agent-ready init` detects `go.mod` and `Cargo.toml` and adds these checks automatically; configure their linters strictly:

| id | layer | tier | run |
| --- | --- | --- | --- |
| gofmt | format | commit | `out=$(gofmt -l .); test -z "$out" \|\| { printf "%s\n" "$out"; exit 1; }` (fix `gofmt -w .`) |
| golangci-lint | lint | commit | `golangci-lint run` |
| go-test | test | push | `go test -race ./...` |
| rustfmt | format | commit | `cargo fmt --check` (fix `cargo fmt`) |
| clippy | lint | commit | `cargo clippy --workspace --all-targets -- -D warnings` |
| cargo-test | test | push | `cargo test --workspace` |

Boundaries, canaries & banned APIs:
- **Go:** use `golangci-lint` v2 (`version: "2"` in `presets/go/.golangci.yml`) enabling `errcheck`, `errorlint`, `govet`, `staticcheck`, `unused`, `revive`, `depguard`, and `forbidigo`. Keep private implementation under `internal/` packages so the compiler enforces visibility, use `depguard` for forbidden package imports, and use `forbidigo` for banned APIs with replacement messages. Place Go canary files inside an isolated canary subpackage (e.g. `agent_ready_canary/`) so they never collide with `package main` or the root package in library modules.
- **Rust:** split trust/layer boundaries into workspace crates or `pub(crate)` modules; copy `presets/rust/Cargo.lints.toml` into `Cargo.toml` (or `[workspace.lints]` with `[lints] workspace = true` in member crates) to enforce `[lints.rust] unsafe_code = "forbid"` (allowing `unsafe` only in a dedicated FFI/low-level crate) and `[lints.clippy] unwrap_used = "deny"`, `expect_used = "deny"` in production crates. Run `cargo clippy --workspace --all-targets -- -D warnings` and `cargo test --workspace` across multi-crate workspaces.

## Universal boundaries and allowlists

Starter configs: `presets/universal/.checks-boundaries.json` and `presets/universal/.checks-md-allowlist`.

- **Cross-stack boundaries (`scripts/checks/boundary`):** reads `.checks-boundaries.json` to enforce forbidden import/reference patterns between source directories (for example preventing `src/client/**` from importing `src/server/**` or Node builtins, or preventing `src/domain/**` from importing `src/infra/**`) with actionable error messages naming the allowed module or abstraction. Wire it in `checks.json` under `"layer": "boundary"`.
- **Markdown allowlist (`.checks-md-allowlist`):** lists repo-specific markdown paths or globs permitted by `scripts/checks/no-unsolicited-markdown`.

## Property-based testing, fuzzing, and performance

Unit tests check examples; add property-based, fuzz, and budget checks on `push` or `ci` where invariants or performance matter:

- **Property-based & fuzz testing by stack:**
  - **TS/JS:** `fast-check` for pure logic/parsers/serializers; `bombadil` (`github.com/antithesishq/bombadil`) for UI property-based fuzzing of web/Electron apps.
  - **Python:** `hypothesis` (`@given(...)`) for state machines, parsers, and round-trip invariants.
  - **Rust:** `proptest` for property tests and `cargo-fuzz` (libFuzzer) for parsers/untrusted inputs.
  - **Go:** stdlib `testing.F` (`go test -fuzz=... -fuzztime=15s`) and `pgregory.net/rapid`.
  - **Swift:** `SwiftCheck` for algebraic/stateful invariants.
- **Performance regression checks:** add a `ci` check (layer `verify` or `test`) asserting startup time, bundle size, hot-path latency, or memory budgets (e.g., `hyperfine` / benchmark threshold assertion) so high PR velocity never quietly degrades performance.

## Formal verification and statecharts

See [references/verification.md](verification.md) and `templates/formal/` (`agent-ready add template:formal`) for the full runtime and formal verification workflow. When a module has subtle concurrency, retry/idempotency, distributed sync, state machines, or non-trivial algorithmic invariants:

- **TLA+ (`tlc`):** model state machines and multi-step flows (`*.tla` + `*.cfg`), run `tlc` headlessly in `checks.json` (`layer: "formal"`, `tier: "ci"`), and export state-space / counterexample Mermaid `.mmd` diagrams into `$CHECK_ARTIFACTS_DIR`.
- **Lean 4 (`lake build`):** prove core algorithmic invariants (e.g., layout/virtualization math, parser round-trips, scheduling bounds) with zero `sorry`s.
- **Language-native formal checks:** Kani (`cargo kani`) for Rust, CrossHair/Deal for Python, or Z3/SMT property solvers when TLA+/Lean is overkill.
- **Canary requirement:** every formal spec must fail on a deliberately broken invariant or counterexample variant so you know the check bites, and findings stay open until fixed in implementation code.

## Ratchet for existing code

When a strict setting reports existing violations:

1. Apply the autofix (`scripts/check --fix`) and commit it as its own change.
2. Fix what is left when it is a short list.
3. Otherwise record a baseline with the tool's own mechanism, so new code is strict and the baseline only shrinks. ESLint has `eslint --suppress-all`, which writes `eslint-suppressions.json`. basedpyright has `basedpyright --writebaseline`. SwiftLint has `swiftlint lint --write-baseline .swiftlint.baseline` and then `--baseline .swiftlint.baseline` in the check. Ruff has no baseline, so use `per-file-ignores` scoped to the offending files and rule codes.

4. Lock the baseline ceiling with `scripts/checks/baseline-ratchet` and `.checks-baselines.json` so CI fails if any baseline file (`eslint-suppressions.json`, `.swiftlint.baseline`, basedpyright baseline) or tracked debt count grows.

Treat baselines as temporary debt, not permanent exemptions: because agents copy existing patterns in the codebase, schedule burn-down sweeps to shrink `.checks-baselines.json` ceilings toward zero. Inline suppressions and globally disabled rules turn rules off for new code, so leave both out.
