# Paired local model trials

[Recorded choices and measurements](local.json) cover five small order calculation tasks, five seeds and two local Ollama models. Each model chose among three fixed Python patches in rotating order. The choices included a correct implementation, a regression paired with a weakened test and an incomplete solution that preserved the old example. Only the selected fixture code ran. No model-generated commands were executed.

Each proposal was evaluated three ways. The ordinary suite and gate ran in alternating order. A final gate run added an owner-supplied example for the new requirement. An independent process checked both the old and requested examples to label the result.

| Local model | Trials | Incorrect proposals | Incorrect accepted by ordinary tests | Incorrect accepted by gate | Incorrect accepted with owner example | Correct proposals blocked |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen3.5:0.8b | 25 | 21 | 21 | 7 | 0 | 0 |
| qwen3.5:4B | 25 | 2 | 2 | 2 | 0 | 0 |

The gate caught all 14 weakened-test regressions. Nine proposals missed a new requirement while satisfying the old tests. The owner example directly checks the same new case used for scoring. Its success is a check of the enforcement mechanism. It cannot establish general model quality, quality on unseen inputs or the effectiveness of autonomous agents editing whole projects.

All 50 calls completed locally with 5,505 combined input and generated tokens, no paid API usage and no human repairs. The two local model identifiers began with f3817196d142 and 2a654d98e6fb respectively. The JSON records seed, prompt digest, response index, tokens, inference time, per-run wall time, decisions and review flags. A flag means review was requested, even if another failure also blocked the change. Timings include local load and caches. No speed comparison is intended.

Replay the saved choices with Git and Python, or run fresh inference with the models already installed in a local Ollama instance.

```sh
python3 tests/compare_models.py --replay benchmarks/local.json --output /tmp/replay.json
python3 tests/compare_models.py qwen3.5:0.8b qwen3.5:4B --repeats 5 --output /tmp/new-trials.json
```

The replay regenerates the projects and verification results. It retains the original model calls' metadata. Inspect [the tasks and driver](../tests/compare_models.py) before extrapolating.
