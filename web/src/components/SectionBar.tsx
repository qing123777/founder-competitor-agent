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
  { id: "competitor-prices", label: "What your competitors charge" },
  { id: "evidence-matrix", label: "Evidence matrix" },
  { id: "follow-up", label: "Follow-up questions" },
];

/**
 * A bar of the page's sections that stays under the header while the page scrolls, marking the section in view
 * (picked by the owner on 2026-12-16, prototype option A "section bar"). A button per section scrolls to it:
 * the address's hash holds the run, so the bar cannot use links to `#id`.
 */
export function SectionBar({ sections = RESULT_SECTIONS }: { sections?: PageSection[] }) {
  const [current, setCurrent] = useState(sections[0]?.id);

  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    // A section is current while it crosses a band near the top of the screen.
    const watcher = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setCurrent(e.target.id);
      },
      { rootMargin: "-25% 0px -65% 0px" },
    );
    for (const s of sections) {
      const el = document.getElementById(s.id);
      if (el) watcher.observe(el);
    }
    return () => watcher.disconnect();
  }, [sections]);

  const go = (id: string) => {
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    document.getElementById(id)?.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "start" });
    setCurrent(id);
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
