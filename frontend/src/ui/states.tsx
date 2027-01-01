import type { ReactNode } from "react";
import { Button } from "./Button";
import { Card } from "./Card";

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <Card className="flex flex-col items-center gap-3 py-10 text-center">
      <p className="font-semibold text-[17px]">{title}</p>
      <div className="max-w-md space-y-3 text-ink-2">{children}</div>
    </Card>
  );
}

export function ErrorState({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <Card className="flex flex-col items-center gap-3 py-10 text-center">
      <p role="alert">{error.message}</p>
      <Button onClick={retry}>Erneut versuchen</Button>
    </Card>
  );
}

export function Skeleton({ className = "h-32" }: { className?: string }) {
  return (
    <div aria-busy="true" className={`animate-pulse rounded-[20px] bg-grid ${className}`}>
      <span className="sr-only">Lädt</span>
    </div>
  );
}
