import test from "node:test";
import assert from "node:assert/strict";
import { reprints } from "../custom_components/printmate/frontend/calc.js";

test("Rester skal passe med materiale, diameter og ti procent ekstra", () => {
  const spool = {id:"a",left:110,material:"PLA"};
  const spools = [spool,{...spool,id:"b",diameter:2.85},{...spool,id:"c",material:"ABS"}];
  const print = (name, grams, id="a") => ({name,outcome:"done",use:[{spool:id,grams}]});
  const prints = [print("Tag",100), print("Tag",70), print("Hus",101), print("B",20,"b"), print("C",20,"c"),
    {...print("Fejl",10), outcome:"failed"}, {...print("To",10),use:[{spool:"a",grams:10},{spool:"b",grams:11}]}];
  assert.deepEqual(reprints(spool,spools,prints), [["Tag",100]]);
  assert.deepEqual(reprints({...spool,left:109},spools,prints), []);
});
