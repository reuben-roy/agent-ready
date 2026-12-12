# Test a user journey against a state model

Start the real app with disposable test data and a known initial state. The driver does not reset the app between runs. For repeatable checks, use a wrapper that starts the fixture, waits for readiness, runs the journey and stops the fixture on exit. Keep the wrapper and model in protected paths. Record only non-sensitive observations.

For a checkout page with a visible status label, put this model in `scripts/verify-checkout.json`. Set the URL and selectors to the actual app.

```json
{
  "driver": "browser",
  "url": "http://127.0.0.1:8080/checkout",
  "viewport": {"width": 390, "height": 800},
  "state": "#status",
  "initial": "open",
  "transitions": {"open": {"pay": "paid"}, "paid": {"retry": "paid"}},
  "steps": [
    {"event": "pay", "click": "#pay", "wait": "#receipt"},
    {"event": "retry", "click": "#retry", "wait": "#already-paid"}
  ]
}
```

Use a pinned Python Playwright installation and Chromium for this driver. Run `scripts/verify-journey scripts/verify-checkout.json` from a registered check with layer `verify`. The runner sets `CHECK_ARTIFACTS_DIR` and clears the previous evidence. A standalone test can set the variable to a fresh temporary directory. To run at different sizes, register separate checks with separate model files. A narrow browser viewport does not exercise a native app.

The driver follows the transition table, observes the actual state after every action and writes `trace.json`. An undefined transition, missing observation, empty journey or mismatch fails. The browser also saves `screen.png`. Use a separate assertion for side effects such as the number of payments. A status label alone cannot show that a card was charged only once.

| Driver | Configuration and actions |
| --- | --- |
| browser | Use a loopback HTTP URL and a CSS selector in `state`. Steps can supply `fill` and `value`, `click`, then `wait` for a visible selector. |
| api | Set a loopback HTTP base `url` and the JSON response field in `state`. Each step supplies `path` and optionally `method`, JSON `body` and expected HTTP `status` (default 200). |
| command | Set `run` to an argument array and `state` to a JSON field. Each invocation reads one step as JSON on stdin and prints one observation object. Persist app state in the test fixture between calls. |
| desktop, mobile | Supply an already running local Appium session URL in `session`, ending in `/session/ID`. Set `state` to an accessibility ID. The driver optionally clicks the `tap` accessibility ID and reads the status element's text. Provision a compatible driver, app and isolated device separately. |

Link the evidence under `journeys` in `.agent-ready.json`. Each check also needs a challenge. For example, use a targeted mutation that changes a successful action into a failed one and expect the driver's mismatch message.

```json
{"journeys": [{"name": "Retry keeps the order paid", "check": "checkout", "evidence": "trace.json"}]}
```

The driver checks the listed path. Include rejection and recovery paths and replay relevant counterexamples from the [formal verification guide](../references/verification.md).

## Explore repeatable action sequences

Keep fixed examples for critical requirements. For repeated actions such as paying, retrying and starting another order, replace the model's `steps` and `transitions` fields with the following fields. Use a local fixture with simulated payments and a real reset button.

```json
{
  "transitions": {
    "open": {"pay": "paid"},
    "paid": {"retry": "paid", "reset": "open"}
  },
  "explore": {
    "seed": 42,
    "count": 12,
    "actions": {
      "pay": {"click": "#pay", "wait": "#receipt"},
      "retry": {"click": "#retry", "wait": "#already-paid"},
      "reset": {"click": "#new-order", "wait": "#pay"}
    }
  }
}
```

The driver chooses from the allowed events at each state. It saves the planned sequence and seed in `events.json` and the observed steps in `trace.json`, including the failing step on a mismatch. Reset the fixture and rerun the same model and seed to reproduce the sequence. Copy the failing prefix into a fixed regression case. Change the seed to sample another path.

Choose 1 to 1,000 actions. Each reachable state must have an outgoing event until the last step. Sampling cannot prove every path works. Test forbidden actions explicitly and check the underlying effects independently.
