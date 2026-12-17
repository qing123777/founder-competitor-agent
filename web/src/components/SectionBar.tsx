import { createContext, useContext, useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

export interface PageSection {
  /** The id of the section's element on the page. */
  id: string;
  label: string;
}

/** The results page's sections, in order. Each element carries the id and `scroll-mt-36`, so a jump lands
 * below the header and this bar. */
export const RESULT_SECTIONS: PageSection[] = [
  { id: "at-a-glance", label: "At a glance" },
  { id: "competitor-prices", label: "What your competitors charge" },
  { id: "evidence-matrix", label: "Evidence matrix" },
  { id: "follow-up", label: "Follow-up questions" },
];

/** A finished run's page 1: what the founder asked for, and the competitors they confirmed. */
export const CHOICE_SECTIONS: PageSection[] = [
  { id: "what-you-asked", label: "What You Asked For" },
  { id: "who-is-closest", label: "Who is closest to you" },
];

/** A finished run's page 2: how the check went, and every fact it checked. */
export const CHECK_SECTIONS: PageSection[] = [
  { id: "check-how", label: "How the check worked" },
  { id: "check-facts", label: "What was checked" },
];

/** The current page's sections, so a section's heading can show the number its button in the bar shows. */
export const SectionNumbers = createContext<PageSection[]>([]);

/** A section's number, as a badge before its heading; nothing when the section is not on a numbered page. */
export function SectionNumber({ id, n }: { id?: string; n?: number }) {
  const sections = useContext(SectionNumbers);
  const at = n ?? sections.findIndex((s) => s.id === id) + 1;
  if (!at) return null;
  return (
    <span
      aria-hidden="true"
      className="grid size-7 shrink-0 place-items-center rounded-full bg-brand font-mono text-[0.8125rem] font-semibold text-brand-foreground"
    >
      {at}
    </span>
  );
}

/**
 * A bar of the page's sections that stays under the header while the page scrolls, marking the section in view
 * (picked by the owner on 2026-12-16, prototype option A "section bar"). A button per section scrolls to it:
 * the address's hash holds the run, so the bar cannot use links to `#id`.
 */
export function SectionBar({
  sections = RESULT_SECTIONS,
  jump = {},
}: {
  sections?: PageSection[];
  /** A section's own way there, in place of a scroll: the evidence matrix is hidden in "Prices only", so
   * going there first shows every fact (as "See your results" does). */
  jump?: Partial<Record<string, () => void>>;
}) {
  const [current, setCurrent] = useState(sections[0]?.id);
  // A clicked button stays lit until the reader scrolls by hand: near the page's end, the smooth scroll to a
  // short section would otherwise light the last one (owner, 2026-12-17).
  const picked = useRef(false);
  useEffect(() => {
    const release = () => {
      picked.current = false;
    };
    window.addEventListener("wheel", release, { passive: true });
    window.addEventListener("touchmove", release, { passive: true });
    window.addEventListener("keydown", release);
    return () => {
      window.removeEventListener("wheel", release);
      window.removeEventListener("touchmove", release);
      window.removeEventListener("keydown", release);
    };
  }, []);

  // The current section is the last one whose top has passed a line a third down the screen; at the page's
  // end, the last one on the page, which may never reach that line.
  useEffect(() => {
    let frame = 0;
    const pick = () => {
      frame = 0;
      if (picked.current) return;
      const shown = sections.filter((s) => document.getElementById(s.id));
      if (!shown.length) return;
      const doc = document.documentElement;
      if (window.innerHeight + window.scrollY >= doc.scrollHeight - 2) {
        setCurrent(shown[shown.length - 1].id);
        return;
      }
      const line = window.innerHeight / 3;
      let at = shown[0].id;
      for (const s of shown) {
        if (
          (document.getElementById(s.id)?.getBoundingClientRect().top ?? Number.POSITIVE_INFINITY) <= line
        ) {
          at = s.id;
        }
      }
      setCurrent(at);
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(pick);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      cancelAnimationFrame(frame);
    };
  }, [sections]);

  const go = (id: string) => {
    picked.current = true;
    setCurrent(id);
    const own = jump[id];
    if (own) return own();
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    document.getElementById(id)?.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "start" });
  };

  return (
    <nav
      aria-label="On this page"
      className="sticky top-[calc(4rem+1px)] z-[5] -mx-4 -mt-4 border-b border-border bg-background/95 px-4 py-2.5 backdrop-blur-sm sm:-mx-8 sm:px-8 lg:-mx-12 lg:px-12"
    >
      <ol className="flex gap-2 overflow-x-auto">
        {sections.map((s, i) => (
          <li key={s.id} className="shrink-0">
            <button
              type="button"
              onClick={() => go(s.id)}
              aria-current={current === s.id ? "true" : undefined}
              className={cn(
                "flex min-h-9 cursor-pointer items-center gap-2 rounded-full border pr-3 pl-1.5 text-[0.8125rem] transition-colors",
                current === s.id
                  ? "border-brand bg-brand text-brand-foreground"
                  : "border-border bg-card text-muted-foreground hover:text-ink-strong",
              )}
            >
              <span
                aria-hidden="true"
                className={cn(
                  "grid size-6 place-items-center rounded-full border font-mono text-[11px] font-semibold",
                  current === s.id
                    ? "border-brand-foreground bg-brand-foreground text-brand"
                    : "border-brand/30 bg-brand-soft text-brand-ink",
                )}
              >
                {i + 1}
              </span>
              <span className="sr-only">{i + 1}. </span>
              {s.label}
            </button>
          </li>
        ))}
      </ol>
    </nav>
  );
}
