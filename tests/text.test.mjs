import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { DENSITY, TEXT, say } from "../custom_components/printmate/frontend/text.js";
import { averageWatts, price } from "../custom_components/printmate/frontend/calc.js";
import { amount, later } from "../custom_components/printmate/frontend/quote.js";

const root = new URL("../custom_components/printmate/", import.meta.url);
const read = (name) => fs.readFileSync(new URL(name, root), "utf8");

test("alle tekster findes på begge sprog og bliver brugt", () => {
  const code = ["printmate", "orders", "quote", "labels", "parts"].map((x) => read(`frontend/${x}.js`)).join("\n");
  for (const [key, pair] of Object.entries(TEXT)) {
    assert.equal(pair.length, 2, key);
    assert.ok(pair.every(Boolean), key);
    const holes = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
    assert.equal(holes(pair[0]), holes(pair[1]), key);
    if (/^(e|f|c|why|r|h|o|p)_/.test(key) || key === "cardTitle") continue; // sat sammen af to dele, eller kortets opsætning
    assert.ok(code.includes(`"${key}"`), `${key} bruges ikke`);
  }
  for (const [, key] of code.matchAll(/this\.t\("(\w+)"/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/this\.field\("(\w+)"/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/say\([\w.]+, "(\w+)"/g)) assert.ok(TEXT[key], key);
});
test("årsagerne er de samme som i Python, og alle har en tekst", () => {
  const list = (text, start) => [...text.split(start)[1].split(/[)\]]/)[0].matchAll(/"(\w+)"/g)].map((m) => m[1]);
  const mine = list(read("frontend/printmate.js"), "const REASONS = [");
  assert.deepEqual(mine, list(read("book.py"), "\nREASONS = ("));
  for (const r of mine) assert.ok(TEXT[`r_${r}`], r);
});
test("materialer er de samme som i Python", () => {
  const rows = [...read("book.py").split("DENSITY = {")[1].split("}")[0].matchAll(/"(\w+)": ([\d.]+)/g)].map((m) => [m[1], +m[2]]);
  assert.deepEqual(rows, Object.entries(DENSITY));
  assert.deepEqual(read("services.yaml").match(/options: \[(.*)\]/)[1].split(", "), Object.keys(DENSITY));
});
test("fejlkoder har en tekst", () => {
  for (const file of ["book.py", "fields.py", "orders.py", "parts.py", "__init__.py", "coordinator.py"]) for (const [, key] of read(file).matchAll(/BookError\("(\w+)"\)/g)) assert.ok(TEXT[`e_${key}`], key);
  for (const file of ["slice.js", "model.js"]) for (const [, key] of read(`frontend/${file}`).matchAll(/new Error\("(\w+)"\)/g)) assert.ok(TEXT[`f_${key}`], key);
});
test("prisoverslagets dage og beløb", () => {
  assert.equal(later("2026-12-30", 14), "2027-01-13");
  assert.equal(later("2028-02-28", 2), "2028-03-01");
  assert.deepEqual(["1.250,50", "1,250.50", "1.500", "12,5", "75", "0", "1 000"].map(amount), [1250.5, 1250.5, 1500, 12.5, 75, 0, 1000]);
  assert.deepEqual(["", "abc", "-5", "1e3", undefined].map(amount), [null, null, null, null, null]);
});
test("pris", () => {
  const c = price({ use: [{ grams: 100, rate: 0.2 }], hours: 5, watts: 200, kwh: 2, wear: 1, count: 3 }, { waste: 10, labour: 200, minutes: 6, profit: 50, vat: 25 });
  // 20 + 2 + 5 = 27, spild 2,7 og løn 20 giver 49,70
  assert.deepEqual([c.cost, c.sale].map((x) => +x.toFixed(4)), [49.7, 93.1875]);
  assert.equal(+c.each.toFixed(4), 31.0625);
  const run = (kwh, h, measured = true) => ({ printer: "a", measured, kwh, start: "2026-01-01T00:00:00Z", end: `2026-01-01T0${h}:00:00Z` });
  assert.equal(Math.round(averageWatts([run(0.4, 2), run(0.2, 2), run(9, 1, false)], "a")), 150);
  assert.equal(averageWatts([], "a"), null);
  assert.equal(say(0, "sent", { n: 2 }), "Sendt til 2 telefoner");
});

test("tal i felter har ingen punktum ved tusinder", () => {
  const code = read("frontend/printmate.js");
  const plain = new Function("n", "digits = 2", code.match(/ {2}plain\(n, digits = 2\) \{\n([\s\S]*?)\n {2}\}/)[1]);
  assert.equal(plain.call({ _hass: { language: "da" } }, 1250.5), "1250,5");
  for (const line of code.split("\n")) assert.ok(!/(this\.field\([^)]*|\.value = [^;]*)this\.num\(/.test(line), line);
});
