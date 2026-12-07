// PROTOTYPE (throwaway, branch prototype-proposal-steps): how strongly the run stage shows what is running
// now. Three variants over the real, scripted run stage (LiveProgress), switchable with ?variant=A|B|C on
// #/design-preview/run-glow. Each variant is only CSS on the real components' own markers: the current
// competitor card (aria-current), its current bar segment (.bg-brand), a busy agent (data-busy) and its text.
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useState } from "react";
import { LiveProgress } from "./LiveProgress";

const brand = (pct: number) => `color-mix(in oklch, var(--brand) ${pct}%, transparent)`;
const CARD = '.glow li[aria-current="step"]';
const BAR = `${CARD} i.bg-brand`;
const BUSY_TEXT = ".glow [data-busy] + span .text-foreground";

const CSS: Record<string, string> = {
  // A: a cobalt halo that breathes around everything that is working.
  A: `
@keyframes pA-halo { 0%,100% { box-shadow: 0 0 0 1px var(--brand), 0 0 4px 0 ${brand(20)} }
                     50% { box-shadow: 0 0 0 1px var(--brand), 0 0 22px 3px ${brand(38)} } }
@keyframes pA-bar { 0%,100% { box-shadow: 0 0 4px 0 ${brand(50)} } 50% { box-shadow: 0 0 12px 2px ${brand(75)}; filter: brightness(1.3) } }
@keyframes pA-face { 0%,100% { filter: drop-shadow(0 0 2px ${brand(30)}) } 50% { filter: drop-shadow(0 0 10px ${brand(70)}) } }
${CARD} { animation: pA-halo 2s ease-in-out infinite }
${BAR} { animation: pA-bar 1.4s ease-in-out infinite }
.glow [data-busy] { animation: pA-face 2s ease-in-out infinite }
${BUSY_TEXT} { color: var(--brand-ink) }
`,
  // B: light runs: a comet around the current card's border, a sweep along its bar, a shimmer on the text.
  B: `
@property --pB-angle { syntax: "<angle>"; inherits: false; initial-value: 0deg; }
@keyframes pB-spin { to { --pB-angle: 360deg } }
@keyframes pB-sweep { from { background-position: -60% 0 } to { background-position: 160% 0 } }
@keyframes pB-text { from { background-position: 100% 0 } to { background-position: 0% 0 } }
${CARD} {
  border-color: transparent !important;
  background:
    linear-gradient(var(--card), var(--card)) padding-box,
    conic-gradient(from var(--pB-angle), transparent 0 62%, ${brand(15)} 72%, var(--brand) 88%, transparent 100%) border-box,
    linear-gradient(var(--border), var(--border)) border-box;
  animation: pB-spin 2.4s linear infinite;
}
${BAR} {
  background-image: linear-gradient(90deg, transparent, rgb(255 255 255 / 0.85), transparent);
  background-size: 45% 100%; background-repeat: no-repeat;
  animation: pB-sweep 1.3s ease-in-out infinite;
}
${BUSY_TEXT} {
  background: linear-gradient(90deg, var(--foreground) 0 40%, var(--brand) 50%, var(--foreground) 60% 100%);
  background-size: 300% 100%; -webkit-background-clip: text; background-clip: text; color: transparent;
  animation: pB-text 2.2s linear infinite;
}
`,
  // C: the evidence-file look: a highlighter pass over the card being read, the bar filling as a stroke,
  // and the busy agent's words marked as it works.
  C: `
@keyframes pC-scan { from { background-position: 160% 0 } to { background-position: -60% 0 } }
@keyframes pC-fill { from { background-position: 100% 0 } to { background-position: 0 0 } }
@keyframes pC-mark { 0% { background-size: 0% 45% } 55%,85% { background-size: 100% 45% } 100% { background-size: 100% 45%; opacity: .2 } }
${CARD} { position: relative; overflow: hidden }
${CARD}::after {
  content: ""; position: absolute; inset: 0; pointer-events: none; mix-blend-mode: multiply;
  background: linear-gradient(100deg, transparent 0 38%, color-mix(in oklch, var(--highlight) 70%, transparent) 46% 54%, transparent 62% 100%);
  background-size: 260% 100%; animation: pC-scan 2.4s var(--ease-glide) infinite;
}
${BAR} {
  background: linear-gradient(90deg, var(--brand) 0 50%, var(--border) 50% 100%);
  background-size: 200% 100%; animation: pC-fill 1.6s ease-in-out infinite;
}
${BUSY_TEXT} {
  background-image: linear-gradient(var(--highlight), var(--highlight));
  background-repeat: no-repeat; background-position: 0 92%;
  animation: pC-mark 2.4s ease-in-out infinite;
}
`,
};

const VARIANTS = [
  { key: "A", name: "Cobalt glow, breathing" },
  { key: "B", name: "Running light and shimmer" },
  { key: "C", name: "Highlighter pass" },
] as const;

export function RunGlowPrototype() {
  const [key, setKey] = useState(() => {
    const v = new URLSearchParams(window.location.search).get("variant");
    return VARIANTS.some((x) => x.key === v) ? (v as string) : "A";
  });
  const at = VARIANTS.findIndex((v) => v.key === key);
  const go = (d: number) => {
    const next = VARIANTS[(at + d + VARIANTS.length) % VARIANTS.length].key;
    const url = new URL(window.location.href);
    url.searchParams.set("variant", next);
    window.history.replaceState(null, "", url);
    setKey(next);
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, [contenteditable]")) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  return (
    <div className="glow">
      <style>{`@media (prefers-reduced-motion: no-preference) {${CSS[key]}}`}</style>
      <LiveProgress />
      <div className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-2 rounded-full bg-black px-3 py-1.5 text-sm text-white shadow-xl">
        <button type="button" aria-label="Previous variant" onClick={() => go(-1)} className="p-1">
          <ChevronLeft className="size-4" />
        </button>
        <span className="min-w-56 text-center">
          {key} ({VARIANTS[at].name})
        </span>
        <button type="button" aria-label="Next variant" onClick={() => go(1)} className="p-1">
          <ChevronRight className="size-4" />
        </button>
      </div>
    </div>
  );
}
