// PROTOTYPE (throwaway, branch ui-polish-1215): before/after switch for the 2026-12-15 polish review.
// ?variant=before | after | after-b in the address (before the #). Not for main.
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect } from "react";

export const VARIANTS = ["before", "after", "after-b"] as const;
const NAMES: Record<string, string> = {
  before: "Before (live today)",
  after: "After · finish notice A",
  "after-b": "After · finish notice B",
};

export const variant = (): string => {
  if (typeof window === "undefined") return "before";
  const v = new URLSearchParams(window.location.search).get("variant");
  return v && (VARIANTS as readonly string[]).includes(v) ? v : "before";
};
export const isAfter = () => variant() !== "before";

function go(step: number) {
  const i = VARIANTS.indexOf(variant() as (typeof VARIANTS)[number]);
  const next = VARIANTS[(i + step + VARIANTS.length) % VARIANTS.length];
  const url = new URL(window.location.href);
  url.searchParams.set("variant", next);
  window.location.href = url.toString();
}

export function PrototypeSwitcher() {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t.closest("input, textarea, [contenteditable]")) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  if (!["localhost", "127.0.0.1"].includes(window.location.hostname)) return null;
  return (
    <div className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-2 rounded-full bg-black px-2 py-1.5 text-sm text-white shadow-lg">
      <button
        type="button"
        aria-label="Previous variant"
        onClick={() => go(-1)}
        className="rounded-full p-1 hover:bg-white/20"
      >
        <ChevronLeft className="size-4" />
      </button>
      <span className="min-w-52 text-center font-medium">{NAMES[variant()]}</span>
      <button
        type="button"
        aria-label="Next variant"
        onClick={() => go(1)}
        className="rounded-full p-1 hover:bg-white/20"
      >
        <ChevronRight className="size-4" />
      </button>
    </div>
  );
}
