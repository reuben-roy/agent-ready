import { total } from "./checkout";
const find = <T extends HTMLElement = HTMLElement>(selector: string) =>
  document.querySelector<T>(selector)!;
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const answer = find("#answer"),
  choice = find("#choice"),
  fix = find("#fix"),
  verdict = find("#verdict");
function outcome(message: string, description: string, fixed = false) {
  choice.hidden = true;
  answer.hidden = false;
  fix.hidden = fixed;
  verdict.textContent = message;
  find("#story").textContent = description;
  const body = find<HTMLTableSectionElement>("tbody");
  body.replaceChildren();
  for (const order of [74, 75, 76]) {
    const expected = order === 74 ? 79 : order;
    const actual = total(order, fixed);
    const row = body.insertRow();
    for (const value of [
      `$${order}`,
      `$${expected}`,
      `$${actual}`,
      expected === actual ? "Pass" : "Fail",
    ])
      row.insertCell().textContent = value;
  }
  verdict.focus();
  window.dispatchEvent(new Event("casechange"));
}
find("#ship").onclick = () =>
  outcome(
    "You shipped a bug.",
    "A customer paid $80 for a $75 order. Your agent made shipping free over $75. You said $75 or more.",
  );
find("#check").onclick = () =>
  outcome(
    "Blocked before release.",
    "The check caught an $80 charge on a $75 order. Your agent used over $75. You said $75 or more.",
  );
fix.onclick = () =>
  outcome(
    "All three pass.",
    "Shipping is now free at $75 or more. The extra $5 is gone. You still decide whether to ship.",
    true,
  );
find("#reset").onclick = () => {
  answer.hidden = true;
  choice.hidden = false;
  find("#ship").focus();
  window.dispatchEvent(new Event("casechange"));
};
const prompt = find<HTMLTextAreaElement>("textarea"),
  base = prompt.value,
  status = find("[role=status]"),
  example = find<HTMLInputElement>("#example");
example.oninput = () => {
  prompt.value =
    base +
    (example.value.trim() ? `\n\nMy example: ${example.value.trim()}` : "");
  status.textContent = "";
};
find("#copy").onclick = async () => {
  const text = prompt.value;
  try {
    await navigator.clipboard.writeText(text);
    if (text === prompt.value)
      status.textContent = "Copied. Paste it into your coding agent.";
  } catch {
    prompt.focus();
    prompt.select();
    status.textContent =
      "Text selected. Copy it manually with your device’s Copy command.";
  }
};
const controls = document.querySelectorAll<HTMLButtonElement>(".tabs button");
const range = find<HTMLInputElement>("[type=range]"),
  play = find("#play");
const lines = Array.from(
  document.querySelectorAll<SVGGElement>("g[data-row]"),
  (group) => {
    const path = group.querySelector("path")!,
      tip = group.querySelector("rect")!;
    const stop = Number(group.dataset.stop),
      length = path.getTotalLength();
    let low = 0,
      high = length;
    for (let i = 0; i < 15; i++) {
      const mid = (low + high) / 2;
      if (path.getPointAtLength(mid).x < (stop === 1 ? 450 : 730)) low = mid;
      else high = mid;
    }
    const point = path.getPointAtLength(high);
    tip.setAttribute("transform", `translate(${point.x} ${point.y})`);
    return { path, tip, stop, length, limit: high / length, progress: 1 };
  },
);
let stage = 0,
  frame = 0;
function draw(progress: number, blend = 1, from: number[] = []) {
  for (const [i, line] of lines.entries()) {
    const blocked = line.stop <= stage;
    const end = Math.min(progress, blocked ? line.limit : 1);
    line.progress = blend === 1 ? end : from[i] + (end - from[i]) * blend;
    line.path.style.strokeDasharray = `${line.progress * line.length} 2000`;
    line.tip.setAttribute(
      "visibility",
      blocked && line.progress === line.limit ? "visible" : "hidden",
    );
  }
}
function pause() {
  cancelAnimationFrame(frame);
  play.textContent = range.valueAsNumber === 100 ? "Replay ↺" : "Resume →";
}
function select(index: number) {
  range.value = "100";
  pause();
  stage = index;
  controls.forEach((b, i) => {
    b.setAttribute("aria-pressed", String(i === stage));
  });
  document.querySelectorAll<HTMLElement>(".readout").forEach((el, i) => {
    el.hidden = i !== stage;
  });
  const from = lines.map((l) => l.progress),
    start = performance.now();
  function tick(now: number) {
    const t = Math.max(0, Math.min(1, (now - start) / 680));
    draw(1, t * t * (3 - 2 * t), from);
    if (t < 1) frame = requestAnimationFrame(tick);
  }
  if (reduced.matches || (index === 0 && from.every((x) => x === 1))) draw(1);
  else frame = requestAnimationFrame(tick);
}
controls.forEach((b, i) => {
  b.onclick = () => select(i);
});
range.oninput = () => {
  pause();
  draw(range.valueAsNumber / 100);
};
play.onclick = () => {
  if (play.textContent === "Pause") {
    pause();
    return;
  }
  cancelAnimationFrame(frame);
  const start = performance.now() - (range.valueAsNumber % 100) * 32;
  play.textContent = "Pause";
  function tick(now: number) {
    const t = Math.max(0, Math.min(1, (now - start) / 3200));
    range.value = String(t * 100);
    draw(t);
    if (t < 1) frame = requestAnimationFrame(tick);
    else pause();
  }
  frame = requestAnimationFrame(tick);
};
new IntersectionObserver(([entry]) => {
  if (!entry.isIntersecting && play.textContent === "Pause") pause();
}).observe(find("#graph"));
select(0);
document.querySelectorAll(".js").forEach((el) => {
  el.classList.remove("js");
});
if (!reduced.matches)
  import("./studio").then(({ mount }) => mount(reduced)).catch(() => {});
