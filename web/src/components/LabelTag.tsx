import { Check, CircleHelp, History, Loader, Quote, Split } from "lucide-react";
import type { Label } from "@/api";
import { cn } from "@/lib/utils";

/** Each label differs in fill, border and icon, not colour alone, so it reads in greyscale and to a
 * screen reader (the text is the label itself). */
const STYLE: Record<Label, { icon: typeof Check; className: string }> = {
  verified: { icon: Check, className: "bg-ink-strong text-primary-foreground border-ink-strong" },
  "company-claimed": { icon: Quote, className: "bg-background text-foreground border-foreground" },
  outdated: { icon: History, className: "bg-secondary text-muted-foreground border-transparent" },
  conflicting: { icon: Split, className: "bg-conflict-tint text-conflict border-conflict" },
  unknown: {
    icon: CircleHelp,
    className: "bg-background text-muted-foreground border-dashed border-line-strong",
  },
};

export function LabelTag({ label, className }: { label: Label | null; className?: string }) {
  if (!label) {
    return (
      <span
        className={cn(
          "inline-flex w-fit items-center gap-1 rounded-sm border border-border px-1.5 py-px text-xs text-muted-foreground",
          className,
        )}
      >
        <Loader aria-hidden="true" className="size-3 animate-spin [animation-duration:2s]" />
        checking
      </span>
    );
  }
  const { icon: Icon, className: tone } = STYLE[label];
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center gap-1 rounded-sm border px-1.5 py-px text-xs font-medium leading-5",
        tone,
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-3 shrink-0" strokeWidth={2.25} />
      {label}
    </span>
  );
}

/** A citation number, in brackets, set in mono so the numbers line up. */
export function CiteNumber({ n }: { n: number }) {
  return <span className="font-mono text-[0.75rem] tabular-nums">[{n}]</span>;
}
