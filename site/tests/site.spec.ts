import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { readFileSync } from "node:fs";
test("Owner can block or ship, correct the threshold and review the data", async ({
  page,
}) => {
  test.setTimeout(90_000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(msg.text());
  });
  await page.goto("/");
  await expect(page.locator(".hero canvas")).toBeVisible();
  await page.getByText("Try the demo").click();
  for (const [action, title] of [
    ["ship", "You shipped a bug."],
    ["check", "Blocked before release."],
  ]) {
    await page.locator(`#${action}`).press("Enter");
    await expect(page.locator("#verdict")).toBeFocused();
    await expect(page.locator("#verdict")).toHaveText(title);
    await expect(page.locator("tbody tr")).toHaveText([
      "$74$79$79Pass",
      "$75$75$80Fail",
      "$76$76$76Pass",
    ]);
    await page.locator("#fix").click();
    await expect(page.locator("tbody tr")).toHaveText([
      "$74$79$79Pass",
      "$75$75$75Pass",
      "$76$76$76Pass",
    ]);
    await page.locator("#reset").click();
  }
  await expect(page.locator("g[data-row]")).toHaveCount(50);
  for (const [stage, count] of [23, 9, 0, 23].entries()) {
    await page
      .locator(".tabs button")
      .nth(stage % 3)
      .click();
    await expect(page.locator(".readout:visible h3")).toHaveText(
      `${count} mistakes got through`,
    );
    await expect(page.locator("rect[visibility=visible]")).toHaveCount(
      23 - count,
    );
  }
  await page.locator("#play").click();
  await page.getByText("Pause", { exact: true }).click();
  await page.locator("[type=range]").fill("50");
  await page.getByText("Resume →").click();
  await expect(page.locator("#play")).toContainText("Replay");
  expect(errors).toEqual([]);
});
test("Setup copies the reviewed prompt and keeps examples local", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/");
  await page.locator(".get").click();
  await page.locator("#example").fill("Count every project.");
  await page.locator("#copy").click();
  await expect(page.getByRole("status")).toContainText("Copied");
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toContain(readFileSync("../PROMPT.md", "utf8").trim());
  expect(copied).toContain("Count every project.");
  expect(copied).toEqual(await page.locator("textarea").inputValue());
  await page.evaluate(() =>
    Object.defineProperty(navigator, "clipboard", { value: undefined }),
  );
  await page.locator("#copy").click();
  await expect(page.getByRole("status")).toContainText("manually");
  await expect(page.locator("textarea")).toBeFocused();
  for (const link of await page.locator("a[href^=https]").all())
    expect(await link.getAttribute("href")).toMatch(
      /^https:\/\/github.com\/reuben-roy\/agent-ready(\/|#|$)/,
    );
});
test("Reduced motion, zoom reflow, phone and intermediate layouts", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  for (const width of [320, 390, 640, 768, 900, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    expect(
      await page.evaluate(() =>
        [...document.querySelectorAll("section,h1,h2")].every(
          (el) =>
            el.scrollWidth <= el.clientWidth + 1 || el.tagName === "SECTION",
        ),
      ),
    ).toBeTruthy();
    await expect(page.locator("canvas")).toHaveCount(0);
    await page.locator("#check").click();
    await expect(page.locator("#answer")).toBeInViewport();
    await page.locator("#reset").click();
  }
  const result = await new AxeBuilder({ page }).analyze();
  expect(
    result.violations.map((v) => [v.id, v.nodes.map((n) => n.target)]),
  ).toEqual([]);
});
test("Without scripts the story, outcomes and setup remain available", async ({
  browser,
  baseURL,
}) => {
  const page = await browser.newPage({ javaScriptEnabled: false });
  await page.goto(baseURL ?? "/");
  await expect(page.locator(".readout:visible")).toHaveCount(3);
  await expect(page.locator("textarea")).toHaveValue(/SKILL.md/);
  await expect(page.locator("noscript")).toContainText("$80", {
    useInnerText: true,
  });
  await page.close();
});
test("Slow renderer and unavailable WebGL retain posters and buttons", async ({
  page,
}) => {
  await page.addInitScript(() =>
    Object.defineProperty(HTMLCanvasElement.prototype, "getContext", {
      value: () => null,
    }),
  );
  await page.route("**/studio*.js", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 500));
    await route.continue();
  });
  await page.goto("/", { waitUntil: "domcontentloaded" });
  await expect(page.locator('.hero img[src="/1.webp"]')).toBeVisible();
  await page.locator("#ship").click();
  await expect(page.locator("#answer")).toBeVisible();
  await page.waitForLoadState("networkidle");
  await expect(page.locator("canvas")).toHaveCount(0);
});

test("First setup film is optional and has English captions", async ({
  page,
}) => {
  await page.goto("/#setup");
  const film = page.getByLabel("Agent Ready setup walkthrough");
  await expect(film).toHaveAttribute("controls", "");
  await expect(film).toHaveAttribute("preload", "none");
  await expect(film.locator("track")).toHaveAttribute("kind", "captions");
  await expect(film.locator("track")).toHaveAttribute("srclang", "en");
  const source = await page.request.get("/first-run.mp4");
  expect(source.ok()).toBeTruthy();
  expect((await source.body()).subarray(4, 8).toString()).toBe("ftyp");
  const cues = await page.request.get("/first-run.vtt");
  expect(await cues.text()).toContain("WEBVTT");
});
