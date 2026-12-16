import { test } from "node:test";
import assert from "node:assert/strict";
import { total } from "../src/checkout.ts";
test("Free shipping starts at exactly $75", () => {
  assert.deepEqual(
    [74, 75, 76].map((order) => total(order, true)),
    [79, 75, 76],
  );
  assert.deepEqual(
    [74, 75, 76].map((order) => total(order, false)),
    [79, 80, 76],
  );
});
