import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

export interface PageSection {
  /** The id of the section's element on the page. */
  id: string;
  label: string;
}

/** The finished run page's sections, in order. Each element carries the id and `scroll-mt-36`, so a jump
 * lands below the header and this bar. */
export const RESULT_SECTIONS: PageSection[] = [
  { id: "what-you-asked", label: "What You Asked For" },
  { id: "at-a-glance", label: "At a glance" },
  { id: "competitor-prices", label: "What your competitors charge" },
  { id: "evidence-matrix", label: "Evidence matrix" },
  { id: "follow-up", label: "Follow-up questions" },
];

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

  // The current section is the last one whose top has passed a line a third down the screen; at the page's
  // end, the last one on the page, which may never reach that line.
  useEffect(() => {
    let frame = 0;
    const pick = () => {
      frame = 0;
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
                "min-h-9 cursor-pointer rounded-full border px-3 text-[0.8125rem] transition-colors",
                current === s.id
                  ? "border-brand bg-brand text-brand-foreground"
                  : "border-border bg-card text-muted-foreground hover:text-ink-strong",
              )}
            >
              {i + 1}. {s.label}
            </button>
          </li>
        ))}
      </ol>
    </nav>
  );
}
