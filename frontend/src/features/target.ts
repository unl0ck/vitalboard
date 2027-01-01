/** Nur Ziele auf der eigenen Seite: „//fremd“ und „/\fremd“ sind fremde Adressen. */
export function safeTarget(value: string | null): string {
  if (!value?.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return "/";
  return value;
}
