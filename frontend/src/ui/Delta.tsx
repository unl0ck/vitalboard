import { ArrowDown, ArrowUp, Minus } from "lucide-react";

/** Veränderung mit Pfeil. Farbe nur, wenn klar ist, welche Richtung besser ist. */
export function Delta({
  change,
  text,
  higherIsBetter,
}: {
  change: number;
  text: string;
  higherIsBetter: boolean | null;
}) {
  const Icon = change > 0 ? ArrowUp : change < 0 ? ArrowDown : Minus;
  const tone =
    higherIsBetter === null || change === 0
      ? "text-ink-2"
      : change > 0 === higherIsBetter
        ? "text-good"
        : "text-bad";
  return (
    <span className={`inline-flex items-center gap-1 ${tone}`}>
      <Icon size={16} aria-hidden />
      <span className="sr-only">{change > 0 ? "mehr:" : change < 0 ? "weniger:" : "gleich:"}</span>
      {text}
    </span>
  );
}
