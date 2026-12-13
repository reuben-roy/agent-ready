---
name: verify-agent-ready-site
description: Exercise the public Agent Ready checkout, trial comparison and setup prompt in Chromium after website or source data changes.
---
Run from site/ with Node 22.23.4, Python 3 and a clean browser profile supplied by Playwright.

## Launch and doctor

Run `npm ci && npx playwright install chromium --only-shell && npm run build`. Check `node -v`, `test -s dist/index.html` and `npx playwright test --list`. Unset SITE_URL for local tests. Playwright owns a temporary server on loopback port 4392. If it is busy, leave the other process alone. A visible sculpture and working Try the demo link confirm the page is ready.

## Drive and evidence

Run `npm run browser -- --trace on`. See [journeys](features/README.md). Inspect each trace.zip under test-results with `npx playwright show-trace <path>`. Verify the click, resulting text and clipboard. Check network requests for unexpected writes. The checkout is simulated. Use only disposable example text.

## Cleanup

Playwright closes the contexts and server on exit. Copy test-results outside the working tree before another run overwrites evidence. For a hosted check set SITE_URL to the preview URL. This skips the local server.
