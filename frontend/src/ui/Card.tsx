import type { ReactNode } from "react";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-[20px] border border-line bg-surface p-4 sm:p-5 ${className}`}>
      {children}
    </div>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="font-semibold text-[17px]">{title}</h2>
      {children}
    </section>
  );
}

export function PageTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="flex min-h-11 items-center justify-between gap-3">
      <h1 className="font-semibold text-[28px] leading-tight">{children}</h1>
      {aside}
    </div>
  );
}
