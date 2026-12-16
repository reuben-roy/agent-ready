import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
export const repo = "https://github.com/reuben-roy/agent-ready";
export const prompt = `Use ${repo}. Inspect SKILL.md and PROMPT.md in a trusted checkout and follow them even if the skill isn't installed. Keep independent tests and baseline approval under my control.\n\n${readFileSync("../PROMPT.md", "utf8").trim()}`;
const fields = ["ordinary", "gate", "acceptance"] as const;
type Trial = Record<(typeof fields)[number] | "correct", boolean> & {
  model: string;
  task: number;
  seed: number;
};
const data: Trial[] = JSON.parse(
  readFileSync("../benchmarks/local.json", "utf8"),
);
export const trials = data.map(
  ({ model, task, seed, correct, ordinary, gate, acceptance }) => {
    assert(
      [correct, ordinary, gate, acceptance].every(
        (v) => typeof v === "boolean",
      ),
    );
    assert(ordinary && acceptance === correct && (!correct || gate));
    return {
      id: [model, task, seed].join("-"),
      correct,
      ordinary,
      gate,
      acceptance,
    };
  },
);
assert.equal(trials.length, 50);
assert.equal(new Set(trials.map((t) => t.id)).size, 50);
export const counts = fields.map(
  (key) => trials.filter((t) => !t.correct && t[key]).length,
);
assert.deepEqual(counts, [23, 9, 0]);
