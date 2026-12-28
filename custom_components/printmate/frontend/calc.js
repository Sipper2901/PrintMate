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
