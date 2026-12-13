# Agent Ready website

Use Node 22.23.4 and Python 3 from this directory. Run `npm ci`, `npm run check`, `npm test`, `npm run build`, `npx playwright install chromium --only-shell` and `npm run browser`. Run `bash tests/packages.sh` with uv to check CLI archives. [Browser journeys](.agents/skills/verify-agent-ready-site/SKILL.md) describe the assertions and traces.

The static build reads PROMPT.md and benchmarks/local.json from the parent repository. Only dist/ is public. Inter and Anton are self-hosted with their licenses. The WebP posters are compressed renders of the original sculpture and case. The signal is an SVG with one path per proposal.

## Publish

The deploy scripts use the cf CLI with static directory support. Authenticate in the deployment environment. Build once and inspect dist/. Run `npm run deploy:preview -- --dry-run`, then `npm run deploy:preview`. Verify the returned workers.dev URL with `SITE_URL=https://agent-ready-preview.reubenroyk.workers.dev npm run browser`.

For an authorized release check for DNS and route conflicts. Use the same dist/ with `npm run deploy:production -- --dry-run`, then `npm run deploy:production`. Only agent-ready-site takes the custom hostname. Record the version ID and repeat the browser tests with SITE_URL=https://agent-ready.explosion.fun. CI never deploys.

## Rollback

In Cloudflare Workers, open agent-ready-site, Deployments, select the previous verified version and roll back. Verify the canonical URL, assets and clipboard again. For the initial launch with no previous version, detach only agent-ready.explosion.fun from agent-ready-site under Domains & Routes to take it offline. Leave the parent domain, other Workers and preview intact.
