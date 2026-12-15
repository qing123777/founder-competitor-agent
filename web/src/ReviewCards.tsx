import { useState } from "react";
import { CiteNumber, LabelTag } from "@/components/LabelTag";
import { cn } from "@/lib/utils";
import { isAfter } from "@/prototype/variant";
import type { ReviewCard } from "./api";

/** What the card is about, such as "Pro plan, price per seat". */
const factName = (card: ReviewCard) => {
  const plan = card.plan ? `${card.plan} plan` : "Plan";
  if (card.kind === "included") return `${plan}, ${card.unit ?? "usage"} included`;
  const kind = card.kind === "price" ? "price" : "detail";
  return `${plan}, ${kind}${card.unit ? ` per ${card.unit}` : ""}`;
};

/** The page's address without the scheme, such as "fernly.example/faq". */
const pageName = (url: string) => {
  try {
    const u = new URL(url);
    return `${u.hostname.replace(/^www\./, "")}${u.pathname === "/" ? "" : u.pathname}`;
  } catch {
    return url;
  }
};

/** Every conflicting fact as a review card, all at once (prototype variant A). Each starts as "leave in
 * doubt"; the founder changes only the ones they are sure about. */
export function ReviewCards({
  cards,
  onAnswer,
  onDismiss,
}: {
  cards: ReviewCard[];
  onAnswer: (card: ReviewCard, sourceId: number | null) => Promise<void>;
  onDismiss?: (card: ReviewCard, dismissed: boolean) => Promise<void>;
}) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (cards.length === 0) return null;
  const dismissed = new Set(cards.filter((c) => c.dismissed).map((c) => c.id));
  const run = async (card: ReviewCard, act: () => Promise<void>) => {
    setBusy(card.id);
    setError(null);
    try {
      await act();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(null);
    }
  };
  const undismiss = async (card: ReviewCard) => {
    if (card.dismissed) await onDismiss?.(card, false);
  };

  return (
    <section aria-labelledby="cards-heading" className="grid gap-4">
      <div className="grid gap-1">
        <h2 id="cards-heading" className="text-base font-semibold text-ink-strong">
          {cards.length === 1 ? "1 value needs your judgment" : `${cards.length} values need your judgment`}
        </h2>
        <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
          Official pages disagree and neither is newer. Each one starts as “leave in doubt”. Change only the
          ones you are sure about.
        </p>
      </div>
      <ol className="grid gap-3">
        {cards.map((card) => (
          <li
            key={card.id}
            aria-label={`Review card: ${card.company}, ${factName(card)}`}
            className="grid gap-3 rounded-lg border border-border bg-background p-4"
          >
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-ink-strong">{card.company}</span>
              <span className="text-[0.8125rem] text-muted-foreground">· {factName(card)}</span>
              {dismissed.has(card.id) ? (
                <span className="ml-auto rounded-sm border border-line-strong px-1.5 py-px text-xs text-muted-foreground">
                  not a conflict · your call
                </span>
              ) : (
                <LabelTag label="conflicting" className="ml-auto" />
              )}
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {card.sides.map((side) => (
                <Choice
                  key={side.source_id}
                  name={`card-${card.id}`}
                  checked={!dismissed.has(card.id) && card.answer === side.source_id}
                  disabled={busy === card.id}
                  onPick={() =>
                    run(card, async () => {
                      await undismiss(card);
                      await onAnswer(card, side.source_id);
                    })
                  }
                >
                  <span className="text-lg font-semibold text-ink-strong">{side.value_text}</span>
                  <span className="text-[0.8125rem]">
                    <mark className="bg-highlight/60 px-0.5">“{side.quote}”</mark>
                  </span>
                  <span className="font-mono text-xs text-muted-foreground">
                    {pageName(side.url)} · {side.page_date ?? "no date"} <CiteNumber n={side.citation} />
                  </span>
                </Choice>
              ))}
            </div>
            <Choice
              name={`card-${card.id}`}
              checked={!dismissed.has(card.id) && card.answer === null}
              disabled={busy === card.id}
              onPick={() =>
                run(card, async () => {
                  await undismiss(card);
                  await onAnswer(card, null);
                })
              }
            >
              <span className="text-[0.8125rem] text-ink-strong">Leave in doubt: show both values</span>
            </Choice>
            {isAfter() && onDismiss ? (
              <Choice
                name={`card-${card.id}`}
                checked={dismissed.has(card.id)}
                disabled={busy === card.id}
                onPick={() => run(card, () => onDismiss(card, true))}
              >
                <span className="text-[0.8125rem] text-ink-strong">
                  Not a real conflict: both values are right
                </span>
                <span className="text-xs text-muted-foreground">
                  For example, two price tiers on the same page. The values show without the conflict label,
                  marked as your call.
                </span>
              </Choice>
            ) : null}
          </li>
        ))}
      </ol>
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </section>
  );
}

function Choice({
  name,
  checked,
  disabled,
  onPick,
  children,
}: {
  name: string;
  checked: boolean;
  disabled: boolean;
  onPick: () => void;
  children: React.ReactNode;
}) {
  return (
    <label
      className={cn(
        "flex items-start gap-3 rounded-md border p-3 transition-colors",
        checked ? "border-brand bg-brand-soft" : "border-border",
        disabled ? "cursor-default opacity-80" : "cursor-pointer hover:border-line-strong",
      )}
    >
      <input
        type="radio"
        name={name}
        checked={checked}
        disabled={disabled}
        onChange={onPick}
        className="mt-1 accent-[var(--brand)]"
      />
      <span className="grid gap-1">{children}</span>
    </label>
  );
}
