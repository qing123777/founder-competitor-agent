// PROTOTYPE (#12, throwaway, never merge): where the direction question card sits on the run screen.
// ?variant=A puts it above the live progress view, ?variant=B below. Open #/design-preview/run?variant=A.
import { useEffect } from "react";
import type { PendingQuestion } from "@/api";
import { DirectionQuestion } from "@/DirectionQuestion";

export const QUESTION: PendingQuestion = {
  id: 1,
  question: "Two products could be the closest match. Which one should the search follow?",
  options: ["Notion AI (team notes)", "Mem (personal notes)", "Both, compared side by side"],
  asked_by: "main agent",
};

const VARIANTS = ["A", "B"] as const;
const NAMES = { A: "Card above progress", B: "Card below progress" };

export function variantFromUrl(): "A" | "B" | null {
  const v = new URLSearchParams(window.location.search).get("variant");
  return v === "A" || v === "B" ? v : null;
}

export function QuestionCard() {
  return <DirectionQuestion question={QUESTION} onAnswer={async () => {}} />;
}

export function PrototypeSwitcher({ current }: { current: "A" | "B" }) {
  const go = (step: number) => {
    const i = (VARIANTS.indexOf(current) + step + VARIANTS.length) % VARIANTS.length;
    const url = new URL(window.location.href);
    url.searchParams.set("variant", VARIANTS[i]);
    window.location.href = url.toString();
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = document.activeElement;
      if (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  return (
    <div className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-3 rounded-full bg-black px-4 py-2 font-mono text-xs text-white shadow-lg">
      <button type="button" onClick={() => go(-1)}>
        ←
      </button>
      <span>
        {current} ({NAMES[current]})
      </span>
      <button type="button" onClick={() => go(1)}>
        →
      </button>
    </div>
  );
}
