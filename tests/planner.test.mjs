import test from "node:test";
import assert from "node:assert/strict";
import * as mod from "../custom_components/printmate/frontend/planner.js";

test("PrintMate · planner", () => {
assert.equal(mod.difference([0,0,0,255],[255,255,255,255]),100);
assert.equal(mod.difference([5,2,1,0],[5,2,1,255]),0);
assert.equal(mod.difference([],[]),null);
});

test("PrintMate · lokale forslag", () => {
const rows=Array.from({length:3},()=>({use:[{spool:"a",grams:20}],outcome:"failed",reason:"loose"}));
const result=mod.printAdvice(rows,[{id:"a",left:25}]);
assert.equal(result.low.mean,20);
assert.deepEqual(result.reason,["loose",3]);
assert.equal(mod.printAdvice(rows.slice(1),[{id:"a",left:0}]).low,undefined);
});

test("Demoen bruger separate eksempler uden forbindelse til hjemmet", () => {
  const one=mod.example(true), two=mod.example(false);
  assert.equal(one.sample,true);
  const h=one._hass||one._h;
  assert.equal(h.callWS,undefined);
  assert.equal(h.connection,undefined);
  assert.notEqual(h.states,(two._hass||two._h).states);
});
