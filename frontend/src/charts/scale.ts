/** Runde Achsenwerte. Höchstens vier Beschriftungen. */
export function niceScale(min: number, max: number, fromZero: boolean) {
  let low = fromZero ? Math.min(0, min) : min;
  let high = max;
  if (!Number.isFinite(low) || !Number.isFinite(high)) {
    low = 0;
    high = 1;
  }
  if (low === high) {
    const pad = Math.abs(low) * 0.05 || 1;
    low = fromZero ? 0 : low - pad;
    high = high + pad;
  }
  const rough = (high - low) / 3;
  const magnitude = 10 ** Math.floor(Math.log10(rough));
  let step = magnitude;
  let first = 0;
  let last = 0;
  for (const factor of [1, 2, 2.5, 5, 10, 20]) {
    step = factor * magnitude;
    first = Math.floor(low / step) * step;
    last = Math.ceil(high / step) * step;
    if ((last - first) / step <= 3 + 1e-9) break;
  }
  const count = Math.round((last - first) / step);
  const ticks = Array.from({ length: count + 1 }, (_, i) => Number((first + i * step).toFixed(6)));
  return { min: first, max: last, ticks };
}

/** Indizes, deren Beschriftung ohne Überlappung Platz hat. */
export function labelIndices(count: number, width: number, labelWidth = 44): number[] {
  const every = Math.max(1, Math.ceil((count * labelWidth) / Math.max(width, 1)));
  return Array.from({ length: count }, (_, i) => i).filter((i) => (count - 1 - i) % every === 0);
}
