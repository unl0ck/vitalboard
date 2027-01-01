import { X } from "lucide-react";
import { type ReactNode, useEffect, useId, useRef } from "react";
import { IconButton } from "./Button";

export function Dialog({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={id}
      onClose={onClose}
      className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-[20px] border border-line bg-surface p-5 text-ink"
    >
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 id={id} className="font-semibold text-[22px]">
          {title}
        </h2>
        <IconButton label="Schließen" onClick={onClose}>
          <X size={20} aria-hidden />
        </IconButton>
      </div>
      {children}
    </dialog>
  );
}
