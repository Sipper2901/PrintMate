import test from "node:test";
import assert from "node:assert/strict";
import * as mod from "../custom_components/printmate/frontend/planner.js";

test("PrintMate · planner", () => {
assert.equal(mod.difference([0,0,0,255],[255,255,255,255]),100);
assert.equal(mod.difference([5,2,1,0],[5,2,1,255]),0);
assert.equal(mod.difference([],[]),null);
});
