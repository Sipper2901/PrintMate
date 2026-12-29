// Læs en 3D-model (STL eller 3MF), der ikke er slicet endnu: mål, rumfang, et billede og et groft skøn.
// Det sker på skærmen, og filen bliver ikke sendt.
import { readFile, unzip } from "./slice.js";

const MOST = 4e6; // trekanter. Flere kan en telefon ikke have i hukommelsen
const HUGE = 3e8; // bytes
const SHELL = 0.9; // mm væg, bund og top, som de fleste slicere laver fra start
const UNIT = { micron: 0.001, millimeter: 1, centimeter: 10, inch: 25.4, foot: 304.8, meter: 1000 };

/** Er det en STL? Den binære har ingen kendetegn, men længden passer altid med antallet af trekanter. */
async function stlKind(file) {
  const head = await file.slice(0, 84).arrayBuffer();
  if (head.byteLength === 84 && file.size === 84 + 50 * new DataView(head).getUint32(80, true)) return "binary";
  return /^\s*solid\b[\s\S]*?\bfacet\s+normal\b/i.test(await file.slice(0, 2000).text()) ? "text" : "";
}

function binary(buffer) {
  const view = new DataView(buffer);
  const count = view.getUint32(80, true);
  const tri = new Float32Array(count * 9);
  for (let i = 0; i < count; i++) for (let k = 0; k < 9; k++) tri[i * 9 + k] = view.getFloat32(96 + i * 50 + k * 4, true);
  return tri;
}

function plain(text) {
  const found = [];
  for (const m of text.matchAll(/\bvertex\s+(\S+)\s+(\S+)\s+(\S+)/gi)) found.push(+m[1], +m[2], +m[3]);
  return new Float32Array(found.slice(0, found.length - (found.length % 9)));
}

const attr = (tag, name) => (new RegExp(`\\s(?:\\w+:)?${name}\\s*=\\s*["']([^"']*)["']`).exec(tag) || [])[1];
const [X, Y, Z, V1, V2, V3] = ["x", "y", "z", "v1", "v2", "v3"].map((n) => new RegExp(`\\s${n}\\s*=\\s*["']([^"']*)["']`));
const pick = (tag, re) => +(re.exec(tag) || [])[1];

/** Et 3MF-dokument: hvilke ting der er i det, og hvad der ligger på pladen. */
export function parseModel(xml) {
  const doc = { unit: 1, objects: new Map(), items: [] };
  let now = null;
  for (const [tag, kind] of xml.matchAll(/<(model|object|vertex|triangle|component|item)\b[^>]*>/g)) {
    if (kind === "vertex") now?.points.push(pick(tag, X), pick(tag, Y), pick(tag, Z));
    else if (kind === "triangle") now?.faces.push(pick(tag, V1), pick(tag, V2), pick(tag, V3));
    else if (kind === "model") doc.unit = UNIT[attr(tag, "unit")] || 1;
    else if (kind === "object") {
      now = { points: [], faces: [], uses: [], solid: (attr(tag, "type") || "model") === "model" };
      doc.objects.set(attr(tag, "id"), now);
    } else {
      const use = { id: attr(tag, "objectid"), path: attr(tag, "path"), move: matrix(attr(tag, "transform")) };
      if (kind === "component") now?.uses.push(use);
      else if (attr(tag, "printable") !== "0") doc.items.push(use);
    }
  }
  return doc;
}

function matrix(text) {
  const n = String(text || "").trim().split(/\s+/).map(Number);
  return n.length === 12 && n.every(Number.isFinite) ? n : [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0];
}

/** Først a, så b */
function join(a, b) {
  const out = [];
  for (let r = 0; r < 4; r++) for (let c = 0; c < 3; c++) out.push(a[r * 3] * b[c] + a[r * 3 + 1] * b[3 + c] + a[r * 3 + 2] * b[6 + c] + (r === 3 ? b[9 + c] : 0));
  return out;
}

/** Alle tingene på pladen. Hver ting er en liste med sine dele. */
async function parts3mf(file) {
  const zip = await unzip(file);
  const clean = (path) => path.replace(/^\//, "");
  const docs = new Map();
  const load = async (path) => {
    if (!docs.has(path)) {
      const entry = zip.get(path);
      if (!entry) throw new Error("format");
      if (entry.size > HUGE) throw new Error("big");
      docs.set(path, parseModel(new TextDecoder().decode(await entry.read())));
    }
    return docs.get(path);
  };
  const rels = zip.get("_rels/.rels");
  const links = rels ? [...new TextDecoder().decode(await rels.read()).matchAll(/<Relationship\b[^>]*>/g)].map(([tag]) => tag) : [];
  const link = links.find((tag) => /\/3dmodel$/.test(attr(tag, "Type") || ""));
  const root = link ? clean(attr(link, "Target") || "") : [...zip.keys()].find((path) => /\.model$/i.test(path));
  if (!root) throw new Error("format");
  const { unit, items, objects } = await load(root);
  let count = 0;
  const collect = async (path, use, move, depth, into) => {
    const from = use.path ? clean(use.path) : path;
    const object = (await load(from)).objects.get(use.id);
    if (!object || !object.solid || depth > 8) return;
    const { points, faces } = object;
    if ((count += faces.length / 3) > MOST) throw new Error("big");
    if (faces.length) {
      const tri = new Float32Array(faces.length * 3);
      faces.forEach((v, i) => {
        const [x, y, z] = [points[v * 3], points[v * 3 + 1], points[v * 3 + 2]];
        for (let c = 0; c < 3; c++) tri[i * 3 + c] = (x * move[c] + y * move[3 + c] + z * move[6 + c] + move[9 + c]) * unit;
      });
      into.push(tri);
    }
    for (const next of object.uses) await collect(from, next, join(next.move, move), depth + 1, into);
  };
  const parts = [];
  for (const item of items.length ? items : [...objects.keys()].map((id) => ({ id, move: matrix() }))) {
    const meshes = [];
    await collect(root, item, item.move, 0, meshes);
    if (meshes.length) parts.push(meshes);
  }
  return parts;
}

/** Mål i mm, rumfang i mm³ og overflade i mm² */
export function measure(parts) {
  const found = { count: parts.length, size: [0, 0, 0], volume: 0, area: 0, open: false, meshes: parts.flat() };
  for (const meshes of parts) {
    const low = [Infinity, Infinity, Infinity];
    const high = [-Infinity, -Infinity, -Infinity];
    for (const tri of meshes) {
      const [ox, oy, oz] = tri; // regn ud fra et punkt på modellen, så tallene ikke bliver upræcise
      let volume = 0;
      let area = 0;
      const lean = [0, 0, 0];
      for (let i = 0; i < tri.length; i += 9) {
        for (let k = 0; k < 9; k++) {
          const v = tri[i + k];
          if (!Number.isFinite(v)) throw new Error("format");
          if (v < low[k % 3]) low[k % 3] = v;
          if (v > high[k % 3]) high[k % 3] = v;
        }
        const [nx, ny, nz] = normal(tri, i);
        volume += (tri[i] - ox) * nx + (tri[i + 1] - oy) * ny + (tri[i + 2] - oz) * nz;
        area += Math.hypot(nx, ny, nz) / 2;
        lean[0] += nx / 2;
        lean[1] += ny / 2;
        lean[2] += nz / 2;
      }
      found.volume += Math.abs(volume / 6);
      found.area += area;
      // På en lukket model går siderne op med hinanden. Gør de ikke det, er der hul i den
      if (Math.hypot(...lean) > area * 1e-3) found.open = true;
    }
    const size = high.map((v, k) => v - low[k]);
    if (Math.max(...size) > Math.max(...found.size)) found.size = size;
  }
  if (!(found.area > 0)) throw new Error("format");
  return found;
}

function normal(tri, i) {
  const [ax, ay, az] = [tri[i + 3] - tri[i], tri[i + 4] - tri[i + 1], tri[i + 5] - tri[i + 2]];
  const [bx, by, bz] = [tri[i + 6] - tri[i], tri[i + 7] - tri[i + 1], tri[i + 8] - tri[i + 2]];
  return [ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx];
}

/** Et groft skøn i gram: en massiv skal med fyld indeni. Støtte er ikke talt med. */
export function estimate(model, { infill = 15, scale = 100, density = 1.24 } = {}) {
  const s = scale / 100;
  const volume = model.volume * s ** 3;
  const shell = Math.min(volume, model.area * s ** 2 * SHELL);
  return ((shell + ((volume - shell) * Math.min(100, Math.max(0, infill))) / 100) * density) / 1000;
}

/** Tegn modellen skråt oppefra. Svarer med pixels (RGBA) til et kvadratisk billede. */
export function paint(meshes, side, color = "#3f5fa8") {
  const pixels = new Uint8ClampedArray(side * side * 4);
  const depth = new Float32Array(side * side).fill(-Infinity);
  const rgb = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16) || 0);
  const [cy, sy, cp, sp] = [Math.cos(0.6), Math.sin(0.6), Math.cos(0.5), Math.sin(0.5)];
  // højre, op og ud mod den, der kigger
  const turn = (x, y, z) => {
    const back = x * sy + y * cy;
    return [x * cy - y * sy, z * cp + back * sp, z * sp - back * cp];
  };
  let [l, r, b, t] = [Infinity, -Infinity, Infinity, -Infinity];
  for (const tri of meshes) for (let i = 0; i < tri.length; i += 3) {
    const [x, y] = turn(tri[i], tri[i + 1], tri[i + 2]);
    l = Math.min(l, x);
    r = Math.max(r, x);
    b = Math.min(b, y);
    t = Math.max(t, y);
  }
  const zoom = (side * 0.92) / Math.max(r - l, t - b, 1e-9);
  const [mx, my] = [(l + r) / 2, (b + t) / 2];
  for (const tri of meshes) for (let i = 0; i < tri.length; i += 9) {
    const p = [0, 3, 6].map((k) => {
      const [x, y, z] = turn(tri[i + k], tri[i + k + 1], tri[i + k + 2]);
      return [side / 2 + (x - mx) * zoom, side / 2 - (y - my) * zoom, z];
    });
    const [[x0, y0, z0], [x1, y1, z1], [x2, y2, z2]] = p;
    const whole = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0);
    if (!whole) continue;
    const n = turn(...normal(tri, i));
    const long = Math.hypot(...n) || 1;
    // Lyset kommer fra venstre over skulderen. Vender en flade forkert, bliver den tegnet alligevel
    const light = 0.35 + 0.65 * Math.max(0, ((n[2] < 0 ? -1 : 1) * (-0.4 * n[0] + 0.7 * n[1] + 0.6 * n[2])) / long);
    const shade = rgb.map((v) => (v * 0.85 + 30) * light);
    for (let y = Math.max(0, Math.ceil(Math.min(y0, y1, y2) - 0.5)); y <= Math.min(side - 1, Math.max(y0, y1, y2) - 0.5); y++) {
      for (let x = Math.max(0, Math.ceil(Math.min(x0, x1, x2) - 0.5)); x <= Math.min(side - 1, Math.max(x0, x1, x2) - 0.5); x++) {
        const [px, py] = [x + 0.5, y + 0.5];
        const w1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / whole;
        const w2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / whole;
        if (w1 < 0 || w2 < 0 || w1 + w2 > 1) continue;
        const at = y * side + x;
        const z = z0 + w1 * (z1 - z0) + w2 * (z2 - z0);
        if (z <= depth[at]) continue;
        depth[at] = z;
        pixels.set(shade, at * 4);
        pixels[at * 4 + 3] = 255;
      }
    }
  }
  return pixels;
}

/** En fil fra sliceren giver gram og tid. En model, der ikke er slicet, giver `model` med mål og rumfang. */
export async function readAny(file) {
  const kind = await stlKind(file);
  if (kind) {
    if (file.size > HUGE || (kind === "binary" && file.size > 84 + 50 * MOST)) throw new Error("big");
    return { name: file.name, model: measure([[kind === "binary" ? binary(await file.arrayBuffer()) : plain(await file.text())]]) };
  }
  try {
    return await readFile(file);
  } catch (err) {
    if ((await file.slice(0, 2).text()) !== "PK" || !["unsliced", "empty"].includes(err.message)) throw err;
    const parts = await parts3mf(file);
    if (!parts.length) throw err;
    return { name: file.name, model: measure(parts) };
  }
}
