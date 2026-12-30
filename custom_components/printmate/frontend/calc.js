// Prisen på et print: hvad det koster at lave, og hvad det kan sælges for.
export function price({ use, hours, watts, kwh, wear, count = 1 }, s) {
  const n = Math.max(1, Math.round(count) || 1);
  const filament = use.reduce((sum, u) => sum + u.grams * u.rate, 0);
  const power = (watts / 1000) * hours * kwh;
  const worn = wear * hours;
  const waste = ((filament + power + worn) * s.waste) / 100; // en del af printene går galt
  const labour = (s.labour * s.minutes) / 60;
  const cost = filament + power + worn + waste + labour;
  const profit = (cost * s.profit) / 100;
  const vat = ((cost + profit) * s.vat) / 100;
  return { filament, power, wear: worn, waste, labour, cost, profit, vat, sale: cost + profit + vat, each: (cost + profit + vat) / n };
}

/** Gennemsnitligt forbrug i watt fra de prints, der er målt. */
export function averageWatts(prints, printer) {
  let [kwh, hours] = [0, 0];
  for (const p of prints) if (p.printer === printer && p.measured) {
    kwh += p.kwh;
    hours += (new Date(p.end) - new Date(p.start)) / 36e5;
  }
  return hours >= 0.5 ? (kwh / hours) * 1000 : null;
}

// Forsigtige forslag fra historikken. Samme navn kan være printet med flere profiler.
export function reprints(spool, spools, prints) {
  if (!spool?.material || spool.material === "Other" || !(spool.left > 0)) return [];
  const matching = new Set(spools.filter((s) => s.material === spool.material
    && (s.diameter || 1.75) === (spool.diameter || 1.75)).map((s) => s.id));
  const models = new Map();
  for (const p of prints) {
    if (p.outcome !== "done" || !p.name?.trim() || p.use?.length !== 1) continue;
    const use = p.use[0], name = p.name.trim();
    if (!matching.has(use.spool) || !(use.grams > 0)) continue;
    models.set(name, Math.max(models.get(name) || 0, use.grams));
  }
  return [...models].filter(([, grams]) => grams * 1.1 <= spool.left + 1e-8)
    .sort((a, b) => b[1] - a[1]).slice(0, 10);
}
