import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
test("Client modules stay browser-only", () => {
  for (const path of readdirSync("src").filter(
    (name) => name.endsWith(".ts") && name !== "data.ts",
  )) {
    assert.doesNotMatch(
      readFileSync(`src/${path}`, "utf8"),
      /['"](?:node:|\.\/data|.*benchmarks\/)/,
    );
  }
});
test("Both workflow triggers include source changes", () => {
  const workflow = readFileSync("../.github/workflows/site.yml", "utf8");
  const paths = workflow.split("\n").filter((line) => line.includes("paths:"));
  assert.equal(paths.length, 2);
  for (const path of paths)
    for (const input of ["site/**", "PROMPT.md", "benchmarks/local.json"])
      assert.ok(path.includes(input));
});
