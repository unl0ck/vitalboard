const LOCALE = "de-DE";

export function number(value: number, decimals = 0): string {
  return new Intl.NumberFormat(LOCALE, {
    minimumFractionDigits: 0,
    maximumFractionDigits: decimals,
  }).format(value);
}

/** Stunden als „7 Std. 24 Min.“. */
export function hours(value: number): string {
  const total = Math.round(value * 60);
  const h = Math.floor(total / 60);
  const m = total % 60;
  if (!h) return `${m} Min.`;
  return m ? `${h} Std. ${m} Min.` : `${h} Std.`;
}

export function quantity(value: number, unit: string, decimals = 0): string {
  if (unit === "h") return hours(value);
  return `${number(value, decimals)} ${unit}`;
}

/** Nur das Datum aus „2026-01-05“ oder „2026-01-05T08:00“, ohne Zeitzonen-Rechnerei. */
export function parseDay(text: string): Date {
  const [year = 1970, month = 1, day = 1] = text.slice(0, 10).split("-").map(Number);
  return new Date(year, month - 1, day);
}

export function isoDay(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

const formatDay = (date: Date, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat(LOCALE, options).format(date);

export function day(text: string, today = isoDay(new Date())): string {
  const key = text.slice(0, 10);
  if (key === today) return "Heute";
  const yesterday = parseDay(today);
  yesterday.setDate(yesterday.getDate() - 1);
  if (key === isoDay(yesterday)) return "Gestern";
  const date = parseDay(key);
  const sameYear = key.slice(0, 4) === today.slice(0, 4);
  return formatDay(date, {
    weekday: "short",
    day: "numeric",
    month: "long",
    year: sameYear ? undefined : "numeric",
  });
}

export const shortDay = (text: string) =>
  formatDay(parseDay(text), { day: "numeric", month: "numeric" });
export const weekday = (text: string) => formatDay(parseDay(text), { weekday: "short" });
export const monthName = (text: string) => formatDay(parseDay(text), { month: "short" });
export const monthYear = (text: string) =>
  formatDay(parseDay(text), { month: "long", year: "numeric" });

/** Zeitpunkt mit Zeitzone vom Server, in der Zeit des Geräts. */
export function dateTime(text: string): string {
  return formatDay(new Date(text), {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
