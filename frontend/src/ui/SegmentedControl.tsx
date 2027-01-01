export function SegmentedControl<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly (readonly [T, string])[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <fieldset className="flex gap-1 rounded-full bg-grid p-1">
      <legend className="sr-only">{label}</legend>
      {options.map(([key, text]) => (
        <button
          key={key}
          type="button"
          aria-pressed={key === value}
          onClick={() => onChange(key)}
          className={`min-h-11 flex-1 rounded-full px-2 font-medium text-[13px] ${key === value ? "bg-surface" : "text-ink-2"}`}
        >
          {text}
        </button>
      ))}
    </fieldset>
  );
}
