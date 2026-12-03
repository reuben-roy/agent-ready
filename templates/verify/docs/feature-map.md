# Feature Map

Map every user- or caller-facing surface in this repository to how it is driven and what observable artifact proves it works.

| Feature | Entry Point | How to Drive | Observable Proof & Artifact |
| --- | --- | --- | --- |
| Example flow | `app start` / `/` | Launch surface, trigger primary action, assert output | Exit 0, expected DOM/stdout, `smoke-summary.txt` or `proof.png` |

## Verification Driver

Document the single headless command (for example `scripts/verify-smoke` or a project CLI wrapper) that drives the flows above and writes `.png`, `.webp`, `.mp4`, `.webm`, or `.txt` evidence into `${CHECK_ARTIFACTS_DIR:-.checks/artifacts/verify-smoke}`.

## Gotchas

- Record required seed data, environment variables, isolated ports/temp dirs, and cleanup steps so headless runs stay deterministic and leave no orphaned processes.
