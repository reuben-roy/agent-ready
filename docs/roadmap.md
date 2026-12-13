# Agent Ready scope

## Implemented

- Local Git approval, comparison with a trusted base, replay of changed tests, configuration protection, explicit scope, owner decisions and evidence history.
- Independent owner-supplied acceptance tests, targeted mistakes, automatic probes on edited Python operators, and test discovery comparisons. Vitest, pytest, Go and Rust get starter discovery commands. Bug fixes can be reproduced against the approved implementation with the proposed regression tests.
- Browser, loopback API, command and Appium journey drivers with observed state traces and repeatable generated action sequences. Verification and formal modeling templates remain available.
- Claude Code, Codex and Cursor hooks alongside Git hooks, local-only setup and optional GitHub Actions. Organization administrators can render a separate required workflow with pinned tools and an offline container.
- Local Docker isolation for the gate and individual offline tasks, with a sample image for universal checks. Linux runner only.
- Project detection and starter checks for Node, Python, Swift, Go, Rust, Maven/Gradle, Ruby, CMake and Elixir. CI exercises selected native test entries, canaries and the report UI for Node, Python, Go and Rust. The Python and TypeScript fixtures also exercise full installations. The gate checks required tools by stack and reports actual outcomes separately from configuration.
- Local Python wheel and npm package builds, a Homebrew HEAD formula and a [paired model trial](../benchmarks/README.md).

## Boundaries and next evaluations

- An organization must install and test the independent workflow. Local hooks and local approval refs are mutable. A container isolates its own process tree from host resources, while a host agent retains its existing permissions.
- The new stack presets need the target's real dependencies, compiler settings and examples. Native app checks require a provisioned session and real selectors. Validate the adapters against each supported application.
- Test additional mutation operators and qualified discovery formats on real repositories. Track equivalent mutations and false alarms before broadening defaults.
- Compare longer, open-ended coding tasks with independently scored outcomes, including later regressions and repair costs. The local trials use a constrained patch menu.
- Publish signed packages, images and a maintained Homebrew tap only through an owner-authorized release.
