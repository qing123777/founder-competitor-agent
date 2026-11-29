// PROTOTYPE (Module 2, throwaway, never merge): review cards on the "Your review" screen.
// ?variant=A: every card starts as "leave in doubt", sign off any time. ?variant=B: no card answered yet, the
// sign-off stays locked until every card is answered. Open ?variant=A#/design-preview/review.
import { useEffect, useState } from "react";
import { CiteNumber, LabelTag } from "@/components/LabelTag";
import { cn } from "@/lib/utils";

type Variant = "A" | "B";
const NAMES: Record<Variant, string> = {
  A: "Start in doubt, sign off any time",
  B: "Answer every card first",
};

interface Side {
  value: string;
  quote: string;
  page: string;
  date: string;
  cite: number;
}
interface Card {
  id: number;
  company: string;
  what: string;
  sides: [Side, Side];
}

const CARDS: Card[] = [
  {
    id: 1,
    company: "Tidio",
    what: "Growth plan, price per month",
    sides: [
      {
        value: "$59",
        quote: "Growth — $59 per month",
        page: "tidio.com/pricing",
        date: "2026-11-02",
        cite: 4,
      },
      {
        value: "$49",
        quote: "the Growth plan costs $49/mo",
        page: "tidio.com/faq",
        date: "2026-11-02",
        cite: 5,
      },
    ],
  },
  {
    id: 2,
    company: "Replydesk",
    what: "Pro plan, conversations included per month",
    sides: [
      {
        value: "2,000",
        quote: "Pro includes 2,000 conversations",
        page: "replydesk.io/pricing",
        date: "no date",
        cite: 7,
      },
      {
        value: "2,500",
        quote: "up to 2,500 conversations on Pro",
        page: "replydesk.io/help/plans",
        date: "no date",
        cite: 8,
      },
    ],
  },
  {
    id: 3,
    company: "Newo",
    what: "Extra conversation, price each",
    sides: [
      {
        value: "$0.08",
        quote: "$0.08 per additional conversation",
        page: "newo.ai/pricing",
        date: "2026-10-15",
        cite: 10,
      },
      {
        value: "$0.10",
        quote: "overage is billed at $0.10",
        page: "newo.ai/terms",
        date: "2026-10-15",
        cite: 11,
      },
    ],
  },
];

type Answer = 0 | 1 | "doubt" | null;

export function variantFromUrl(): Variant | null {
  const v = new URLSearchParams(window.location.search).get("variant");
  return v === "A" || v === "B" ? v : null;
}

export function useReviewCards(variant: Variant) {
  const [answers, setAnswers] = useState<Record<number, Answer>>(() =>
    Object.fromEntries(CARDS.map((c) => [c.id, variant === "A" ? "doubt" : null])),
  );
  const done = Object.values(answers).filter((a) => a !== null).length;
  const locked =
    variant === "B" && done < CARDS.length
      ? `Answer all ${CARDS.length} review cards to sign off (${done} of ${CARDS.length} done).`
      : null;
  const cards = (
    <ReviewCards
      variant={variant}
      answers={answers}
      onAnswer={(id, a) => setAnswers((x) => ({ ...x, [id]: a }))}
    />
  );
  return { cards, locked };
}

function ReviewCards({
  variant,
  answers,
  onAnswer,
}: {
  variant: Variant;
  answers: Record<number, Answer>;
  onAnswer: (id: number, a: Answer) => void;
}) {
  return (
    <section aria-labelledby="cards-heading" className="grid gap-4">
      <div className="grid gap-1">
        <h2 id="cards-heading" className="text-base font-semibold text-ink-strong">
          {CARDS.length} values need your judgment
        </h2>
        <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
          Two official pages disagree and neither is newer.{" "}
          {variant === "A"
            ? "Each one starts as “leave in doubt”. Change only the ones you are sure about."
            : "Pick the page you trust for each one, or leave it in doubt."}
        </p>
      </div>
      <ol className="grid gap-3">
        {CARDS.map((card) => (
          <li key={card.id} className="grid gap-3 rounded-lg border border-border bg-background p-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-ink-strong">{card.company}</span>
              <span className="text-[0.8125rem] text-muted-foreground">· {card.what}</span>
              <LabelTag label="conflicting" className="ml-auto" />
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {card.sides.map((side, i) => (
                <Choice
                  key={side.page}
                  name={`card-${card.id}`}
                  checked={answers[card.id] === i}
                  onPick={() => onAnswer(card.id, i as 0 | 1)}
                >
                  <span className="text-lg font-semibold text-ink-strong">{side.value}</span>
                  <span className="text-[0.8125rem]">
                    <mark className="bg-highlight/60 px-0.5">“{side.quote}”</mark>
                  </span>
                  <span className="font-mono text-xs text-muted-foreground">
                    {side.page} · {side.date} <CiteNumber n={side.cite} />
                  </span>
                </Choice>
              ))}
            </div>
            <Choice
              name={`card-${card.id}`}
              checked={answers[card.id] === "doubt"}
              onPick={() => onAnswer(card.id, "doubt")}
            >
              <span className="text-[0.8125rem] text-ink-strong">Leave in doubt: show both values</span>
            </Choice>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Choice({
  name,
  checked,
  onPick,
  children,
}: {
  name: string;
  checked: boolean;
  onPick: () => void;
  children: React.ReactNode;
}) {
  return (
    <label
      className={cn(
        "flex cursor-pointer items-start gap-3 rounded-md border p-3 transition-colors",
        checked ? "border-brand bg-brand-soft" : "border-border hover:border-line-strong",
      )}
    >
      <input
        type="radio"
        name={name}
        checked={checked}
        onChange={onPick}
        className="mt-1 accent-[var(--brand)]"
      />
      <span className="grid gap-1">{children}</span>
    </label>
  );
}

export function PrototypeSwitcher({ current }: { current: Variant }) {
  const go = () => {
    const url = new URL(window.location.href);
    url.searchParams.set("variant", current === "A" ? "B" : "A");
    window.location.href = url.toString();
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (document.activeElement instanceof HTMLTextAreaElement) return;
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") go();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  return (
    <div className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-3 rounded-full bg-black px-4 py-2 font-mono text-xs text-white shadow-lg">
      <button type="button" onClick={go}>
        ←
      </button>
      <span>
        {current} ({NAMES[current]})
      </span>
      <button type="button" onClick={go}>
        →
      </button>
    </div>
  );
}
