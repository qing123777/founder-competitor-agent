import { Check, CircleHelp, History, Loader, Quote, Split, UserRound } from "lucide-react";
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

/** What a conflicting claim shows once the founder said on its review card that both values are right: a
 * human choice, never shown as verified (ADR 0009). */
export const YOUR_CALL = "your call";

export function LabelTag({
  label,
  dismissed,
  className,
}: {
  label: Label | null;
  /** The founder called its review card not a real conflict. */
  dismissed?: boolean | null;
  className?: string;
}) {
  if (label === "conflicting" && dismissed) {
    return (
      <span
        className={cn(
          "inline-flex w-fit items-center gap-1 rounded-sm border border-line-strong bg-background px-1.5 py-px text-xs font-medium leading-5 text-muted-foreground",
          className,
        )}
      >
        <UserRound aria-hidden="true" className="size-3 shrink-0" strokeWidth={2.25} />
        {YOUR_CALL}
      </span>
    );
  }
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

export const citeButtonClass =
  "ml-1.5 rounded-sm px-1 font-mono text-xs tabular-nums text-muted-foreground underline decoration-line-strong underline-offset-2 transition-colors hover:bg-secondary hover:text-foreground hover:decoration-foreground aria-expanded:bg-brand aria-expanded:text-brand-foreground aria-expanded:no-underline cursor-pointer";

/** A citation number that opens its source in the citation side panel: the matrix and follow-up answers use
 * the same one. */
export function CiteButton({
  n,
  open,
  onOpen,
  label = `Citation ${n}`,
}: {
  n: number;
  /** Whether its panel is open; leave out for a button that only jumps to another citation. */
  open?: boolean;
  onOpen: (opener: HTMLButtonElement) => void;
  label?: string;
}) {
  return (
    <button
      type="button"
      className={citeButtonClass}
      aria-label={label}
      aria-expanded={open}
      onClick={(e) => onOpen(e.currentTarget)}
    >
      [{n}]
    </button>
  );
}

/** The five labels with one plain line each, beside the evidence matrix (wording from GLOSSARY.md). */
const MEANING: Record<Label, string> = {
  verified: "A source that can settle this kind of fact says so, such as the company's own price page.",
  "company-claimed": "The company says it, and no independent source settles it.",
  outdated: "True at an earlier date; a newer source replaces it.",
  conflicting: "Two usable sources disagree, and neither replaces the other.",
  unknown: "No source could settle it; open the label to see why.",
};

export function LabelLegend() {
  return (
    <dl
      aria-label="What the labels mean"
      className="grid gap-x-4 gap-y-1.5 text-xs sm:grid-cols-[max-content_1fr]"
    >
      {(Object.keys(MEANING) as Label[]).map((label) => (
        <div key={label} className="contents">
          <dt>
            <LabelTag label={label} />
          </dt>
          <dd className="self-center text-muted-foreground">{MEANING[label]}</dd>
        </div>
      ))}
    </dl>
  );
}
