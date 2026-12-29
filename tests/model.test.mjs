import test from "node:test";
import assert from "node:assert/strict";
import { estimate, paint, readAny } from "../custom_components/printmate/frontend/model.js";

const CORNERS = [0, 1].flatMap((x) => [0, 1].flatMap((y) => [0, 1].map((z) => [x, y, z])));
const FACES = [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]];
const near = (a, b, off = 0.01) => assert.ok(Math.abs(a - b) <= off, `${a} er ikke ${b}`);

/** En terning som binær STL. Overskriften er "solid", som mange programmer skriver, selv om filen er binær. */
function stl(side, faces = FACES) {
  const view = new DataView(new ArrayBuffer(84 + 50 * faces.length));
  [..."solid x"].forEach((c, i) => view.setUint8(i, c.charCodeAt(0)));
  view.setUint32(80, faces.length, true);
  faces.forEach((face, i) => face.forEach((corner, k) => CORNERS[corner].forEach((v, c) => view.setFloat32(96 + i * 50 + k * 12 + c * 4, v * side, true))));
  return view.buffer;
}

/** En zip uden pakning */
function zip(files) {
  const text = new TextEncoder();
  const [body, dir] = [[], []];
  let at = 0;
  for (const [path, content] of Object.entries(files)) {
    const [name, data] = [text.encode(path), text.encode(content)];
    const local = new DataView(new ArrayBuffer(30));
    local.setUint32(0, 0x04034b50, true);
    local.setUint16(26, name.length, true);
    const row = new DataView(new ArrayBuffer(46));
    row.setUint32(0, 0x02014b50, true);
    row.setUint32(20, data.length, true);
    row.setUint32(24, data.length, true);
    row.setUint16(28, name.length, true);
    row.setUint32(42, at, true);
    body.push(local, name, data);
    dir.push(row, name);
    at += 30 + name.length + data.length;
  }
  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint32(12, dir.reduce((n, x) => n + x.byteLength, 0), true);
  end.setUint32(16, at, true);
  return new File([...body, ...dir, end], "x.3mf");
}

const MESH = `<mesh><vertices>${CORNERS.map(([x, y, z]) => `<vertex x="${x}" y="${y}" z="${z}"/>`).join("")}</vertices><triangles>${FACES.map(([a, b, c]) => `<triangle v1="${a}" v2="${b}" v3="${c}"/>`).join("")}</triangles></mesh>`;

test("stl, både binær og som tekst", async () => {
  const { name, model } = await readAny(new File([stl(20)], "terning.stl"));
  assert.deepEqual([name, model.size, model.count, model.open], ["terning.stl", [20, 20, 20], 1, false]);
  near(model.volume, 8000);
  near(model.area, 2400);
  const text = `solid x\n${FACES.map((f) => `facet normal 0 0 0\nouter loop\n${f.map((c) => `vertex ${CORNERS[c].map((v) => (v * 20).toExponential(3)).join(" ")}`).join("\n")}\nendloop\nendfacet`).join("\n")}\nendsolid x\n`;
  near((await readAny(new File([text], "x.stl"))).model.volume, 8000);
});
test("en model med hul bliver opdaget", async () => {
  assert.equal((await readAny(new File([stl(20, FACES.slice(2))], "x.stl"))).model.open, true);
  await assert.rejects(readAny(new File([stl(0)], "x.stl")), /format/);
});
test("3mf med dele i andre filer, enheder og flytning", async () => {
  const parts = {
    "_rels/.rels": '<Relationships><Relationship Target="/3D/top.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>',
    "3D/Objects/a.model": `<model unit="millimeter"><resources><object id="1" type="model">${MESH}</object><object id="9" type="other">${MESH}</object></resources><build/></model>`,
    "3D/top.model": '<model unit="centimeter"><resources><object id="2"><components><component p:path="/3D/Objects/a.model" objectid="1" transform="2 0 0 0 1 0 0 0 1 5 0 0"/><component p:path="/3D/Objects/a.model" objectid="9"/></components></object></resources><build><item objectid="2" transform="0 1 0 -1 0 0 0 0 1 0 0 0"/><item objectid="2" transform="-1 0 0 0 1 0 0 0 1 90 0 0"/><item objectid="2" printable="0"/></build></model>',
  };
  const { model } = await readAny(zip(parts));
  assert.deepEqual([model.count, model.open], [2, false]);
  [10, 20, 10].forEach((v, i) => near(model.size[i], v)); // drejet en kvart omgang
  near(model.volume, 4000);
});
test("en slicet 3mf giver stadig gram, og en tom giver en fejl", async () => {
  const sliced = await readAny(zip({ "Metadata/slice_info.config": '<plate><filament id="1" used_g="3.5"/></plate>', "3D/3dmodel.model": `<model><object id="1">${MESH}</object></model>` }));
  assert.deepEqual([sliced.grams, sliced.model], [[3.5], undefined]);
  await assert.rejects(readAny(zip({ "3D/3dmodel.model": "<model/>" })), /unsliced/);
  await assert.rejects(readAny(new File(["G1 X1\n"], "x.gcode")), /empty/);
});
test("skønnet i gram", () => {
  const cube = { volume: 8000, area: 2400 };
  near(estimate(cube, { infill: 100 }), 9.92);
  near(estimate(cube, { infill: 0 }), 2.68); // 2400 mm² gange 0,9 mm
  near(estimate(cube, { infill: 100, scale: 50 }), 1.24);
  near(estimate({ volume: 100, area: 2400 }, { infill: 0 }), 0.124); // en tynd ting er aldrig tungere end massiv
});
test("billedet viser modellen midt i", async () => {
  const { model } = await readAny(new File([stl(20)], "x.stl"));
  const pixels = paint(model.meshes, 64, "#ff0000");
  const at = (x, y) => [...pixels.slice((y * 64 + x) * 4, (y * 64 + x) * 4 + 4)];
  assert.equal(at(32, 32)[3], 255);
  assert.ok(at(32, 32)[0] > at(32, 32)[1]);
  assert.deepEqual(at(0, 0), [0, 0, 0, 0]);
});
