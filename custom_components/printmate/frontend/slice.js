// Læs forbrug og tid fra en fil, sliceren har lavet. Det sker på telefonen, og filen bliver ikke sendt.
const HEAD = 300000;
const TAIL = 1500000;

/** "1d 2h 3m 4s", "2 hours 5 min" eller "01:02:03" til sekunder */
export function seconds(text) {
  const clock = /^\s*(\d+):(\d+):(\d+)\s*$/.exec(text);
  if (clock) return clock[1] * 3600 + clock[2] * 60 + +clock[3];
  const unit = { d: 86400, h: 3600, m: 60, s: 1 };
  let sum = 0;
  for (const [, n, u] of String(text).matchAll(/([\d.]+)\s*(d|h|m|s)/gi)) sum += n * unit[u.toLowerCase()];
  return Math.round(sum);
}

const list = (text) => String(text).split(/[,;]/).map((x) => parseFloat(x)).map((x) => (Number.isFinite(x) && x > 0 ? x : 0));

/** Gram af et stykke filament i mm */
export const weigh = (mm, density = 1.24, diameter = 1.75) => (Math.PI * (diameter / 2) ** 2 * mm * density) / 1000;

/** Find tallene i teksten fra PrusaSlicer, Orca, Bambu Studio, Cura, SuperSlicer, Simplify3D eller ideaMaker. */
export function parse(text) {
  const get = (re) => (re.exec(text) || [])[1];
  let grams = [];
  const weight = get(/^; ?filament used \[g\] ?= ?(.+)$/im) ?? get(/^; ?total filament weight \[g\] ?: ?(.+)$/im) ?? get(/^; ?(?:plastic|filament) weight: ?([\d.]+) ?g/im);
  if (weight !== undefined) grams = list(weight);
  const total = get(/^; ?total filament used \[g\] ?= ?([\d.]+)/im);
  if (!grams.some(Boolean) && total) grams = list(total);
  if (!grams.some(Boolean)) {
    const mm = get(/^; ?filament used \[mm\] ?= ?(.+)$/im) ?? get(/^; ?total filament length \[mm\] ?: ?(.+)$/im);
    const meters = get(/^; ?filament used: ?(.+)$/im);
    const maker = [...text.matchAll(/^; ?Material#\d+ Used: ?([\d.]+)/gim)].map((m) => +m[1]);
    const lengths = mm ? list(mm) : meters ? list(meters.replace(/m\b/g, "")).map((x) => x * 1000) : maker;
    grams = lengths.map((x) => weigh(x));
  }
  const time = get(/^; ?estimated printing time \(normal mode\) ?= ?(.+)$/im) ?? get(/total estimated time: ?([^;\n]+)/i) ?? get(/^; ?estimated printing time[^=:\n]*[=:] ?(.+)$/im) ?? get(/^; ?build time: ?(.+)$/im) ?? get(/^; ?print time: ?(.+)$/im);
  const cura = get(/^; ?TIME: ?(\d+)/im);
  const raw = time !== undefined && /^\s*[\d.]+\s*$/.test(time) ? Math.round(+time) : seconds(time || "");
  const kinds = get(/^; ?filament_type ?= ?(.+)$/im);
  return { grams: grams.map((g) => Math.round(g * 100) / 100), seconds: raw || +(cura || 0), materials: kinds ? kinds.split(/[;,]/).map((x) => x.trim().replace(/"/g, "")) : [] };
}

async function inflate(data, kind) {
  return new Uint8Array(await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream(kind))).arrayBuffer());
}

/** Prusas binære filer: gå fra blok til blok, og læs kun dem med tal i. */
export async function readBgcode(file) {
  const view = async (from, size) => new DataView(await file.slice(from, from + size).arrayBuffer());
  const start = await view(0, 10);
  const checksum = start.getUint16(8, true) === 1 ? 4 : 0;
  let at = 10;
  let text = "";
  for (let n = 0; n < 200 && at + 8 <= file.size; n++) {
    const head = await view(at, 12);
    const [type, packed, full] = [head.getUint16(0, true), head.getUint16(2, true), head.getUint32(4, true)];
    if (type > 5) throw new Error("format");
    const size = packed ? head.getUint32(8, true) : full;
    const data = at + (packed ? 12 : 8) + (type === 5 ? 6 : 2);
    if (type === 1) break; // her begynder selve koden
    if ([2, 3, 4].includes(type) && packed < 2 && size < 5e6) {
      const raw = new Uint8Array(await file.slice(data, data + size).arrayBuffer());
      const plain = new TextDecoder().decode(packed ? await inflate(raw, "deflate") : raw);
      text += plain.split("\n").map((row) => `; ${row}`).join("\n") + "\n";
    }
    at = data + size + checksum;
  }
  return parse(text);
}

/** Indholdet af en zip: sti til størrelse og en funktion, der læser filen. Kun det, man beder om, bliver pakket ud. */
export async function unzip(file) {
  const tail = new DataView(await file.slice(Math.max(0, file.size - 70000)).arrayBuffer());
  let end = tail.byteLength - 22;
  while (end >= 0 && tail.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0) throw new Error("format");
  const [size, from] = [tail.getUint32(end + 12, true), tail.getUint32(end + 16, true)];
  const dir = new DataView(await file.slice(from, from + size).arrayBuffer());
  const found = new Map();
  for (let at = 0; at + 46 <= dir.byteLength && dir.getUint32(at, true) === 0x02014b50;) {
    const [method, length, full] = [dir.getUint16(at + 10, true), dir.getUint32(at + 20, true), dir.getUint32(at + 24, true)];
    const [name, extra, note, local] = [dir.getUint16(at + 28, true), dir.getUint16(at + 30, true), dir.getUint16(at + 32, true), dir.getUint32(at + 42, true)];
    const path = new TextDecoder().decode(new Uint8Array(dir.buffer, at + 46, name));
    const read = async () => {
      const head = new DataView(await file.slice(local, local + 30).arrayBuffer());
      const data = local + 30 + head.getUint16(26, true) + head.getUint16(28, true);
      const raw = new Uint8Array(await file.slice(data, data + length).arrayBuffer());
      return method === 8 ? inflate(raw, "deflate-raw") : raw;
    };
    found.set(path, { size: Math.max(length, full), read });
    at += 46 + name + extra + note;
  }
  return found;
}

/** Bambus .3mf er en zip med tallene i Metadata/slice_info.config. */
export async function read3mf(file) {
  const info = (await unzip(file)).get("Metadata/slice_info.config");
  if (!info || info.size > 5e6) throw new Error("unsliced");
  return parseBambu(new TextDecoder().decode(await info.read()));
}

const attr = (tag, name) => (new RegExp(`\\b${name}="([^"]*)"`).exec(tag) || [])[1];

function readPlate(xml) {
  const grams = [];
  const materials = [];
  for (const [tag] of xml.matchAll(/<filament\b[^>]*>/g)) {
    const slot = Math.min(31, Math.max(0, (parseInt(attr(tag, "id"), 10) || grams.length + 1) - 1));
    while (grams.length <= slot) {
      grams.push(0);
      materials.push("");
    }
    grams[slot] = parseFloat(attr(tag, "used_g")) || 0;
    materials[slot] = attr(tag, "type") || "";
  }
  const get = (key) => +((new RegExp(`key="${key}" value="(\\d+)"`).exec(xml) || [])[1] || 0);
  return { grams, materials, seconds: get("prediction"), index: get("index") };
}

/** Alle plader i slice_info.config lagt sammen. Er der flere, er de også med hver for sig i `plates`. */
export function parseBambu(xml) {
  const all = [...xml.matchAll(/<plate>([\s\S]*?)<\/plate>/g)].map(([, inner], i) => {
    const p = readPlate(inner);
    return { ...p, index: p.index || i + 1 };
  });
  if (!all.length) throw new Error("unsliced");
  const plates = all.filter((p) => p.grams.some(Boolean));
  const size = Math.max(0, ...plates.map((p) => p.grams.length));
  const slots = Array.from({ length: size }, (_, i) => i);
  const out = {
    grams: slots.map((i) => Math.round(plates.reduce((n, p) => n + (p.grams[i] || 0), 0) * 100) / 100),
    materials: slots.map((i) => (plates.find((p) => p.materials[i]) || { materials: [] }).materials[i] || ""),
    seconds: plates.reduce((n, p) => n + p.seconds, 0),
  };
  return plates.length > 1 ? { ...out, plates } : out;
}

/** Alle slags filer. Kaster en fejl, når der ikke er noget forbrug i. */
export async function readFile(file) {
  const first = new Uint8Array(await file.slice(0, 4).arrayBuffer());
  const magic = String.fromCharCode(...first);
  let found;
  if (magic === "GCDE") found = await readBgcode(file);
  else if (magic.startsWith("PK")) found = await read3mf(file);
  else found = parse(`${await file.slice(0, HEAD).text()}\n${file.size > HEAD ? await file.slice(Math.max(HEAD, file.size - TAIL)).text() : ""}`);
  if (!found.grams.some(Boolean)) throw new Error("empty");
  return { ...found, name: file.name };
}
