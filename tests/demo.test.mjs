// Run from any directory with 'node --test tests/demo.test.mjs'.
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { test } from "node:test";
import vm from "node:vm";

const source = name => readFileSync(new URL("../" + name, import.meta.url), "utf8");
const html = source("demo_template.html");
const script = html.split("<script>")[1].split("</script>")[0];
// Extract the actual browser checker without running the UI or loading libraries.
new vm.Script(script);
const check = vm.runInNewContext(script.slice(0, script.indexOf("function start()")) + "\ncheckEdits");
const cases = JSON.parse(source("results.json")).cases;

test("every original matches the independent offline result and every witness attains the bound", () => {
  assert.ok(cases.length > 0);
  for (const c of cases) {
    const before = JSON.stringify(c);
    const result = check(c.instance, c.candidate, c.proof.optimum);
    assert.equal(result.verdict, c.verdict, c.id);
    assert.equal(result.feasible, c.result.feasible, c.id);
    assert.equal(result.makespan, c.result.makespan, c.id);
    assert.equal(result.gap, c.result.feasible ? c.result.makespan - c.proof.optimum : null, c.id);
    for (const schedule of [c.proof.schedule, c.repair?.schedule].filter(Boolean)) {
      const witness = check(c.instance, schedule, c.proof.optimum);
      assert.equal(witness.verdict, "OPTIMAL", c.id);
      assert.equal(witness.gap, 0, c.id);
    }
    assert.equal(JSON.stringify(c), before, "the checker must preserve the evidence");
  }
});

test("moving the cutter one tick fixes the collision, another tick introduces a gap", () => {
  const c = cases.find(r => r.id === "clash");
  const tryStart = n => check(c.instance, {...c.candidate, "J2.2":n}, c.proof.optimum);
  assert.match(tryStart(2).errors[0], /overlap/);
  assert.equal(tryStart(3).makespan, 5);
  assert.equal(tryStart(3).gap, 0);
  assert.equal(tryStart(4).makespan, 6);
  assert.equal(tryStart(4).gap, 1);
  for (const n of [-1, 1.5, "3", null, true]) assert.equal(tryStart(n).makespan, null);
});

test("missing passes and reversed routes need different repairs", () => {
  for (const [id, op, t, reason] of [["orphan","J1.3",6,/missing/],["route","J1.2",3,/precedence/]]) {
    const c = cases.find(r => r.id === id);
    assert.match(check(c.instance,c.candidate,c.proof.optimum).errors[0],reason);
    assert.equal(check(c.instance,{...c.candidate,[op]:t},c.proof.optimum).verdict,"OPTIMAL");
  }
});
