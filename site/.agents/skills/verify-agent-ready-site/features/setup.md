# Copy and inspect the setup prompt

## Sub-features

Copy and inspect the setup prompt.

## How to get to it (user POV)

Follow Get Agent Ready or scroll to the steel closing section.

## Driving it with Playwright

Run `npm run browser -- -g "Setup copies" --trace on`. Enter a disposable example. Copy and compare clipboard text with the visible prompt. Deny clipboard access and confirm manual selection.

## Gotchas

Clipboard access requires localhost or HTTPS. No example goes to a server.
