// PROTOTYPE (throwaway, branch prototype-checkpoint). Floating variant switcher; never shipped.
/// <reference types="vite/client" />
import { useEffect } from "react";

export interface VariantInfo {
  key: string;
  name: string;
}

function setVariant(key: string, param: string) {
  const [path, query = ""] = window.location.hash.split("?");
  const params = new URLSearchParams(query);
  params.set(param, key);
  history.replaceState(null, "", `${path}?${params.toString()}`);
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}

export function PrototypeSwitcher({
  variants,
  current,
  param = "variant",
}: {
  variants: VariantInfo[];
  current: string;
  param?: string;
}) {
  const index = Math.max(
    0,
    variants.findIndex((v) => v.key === current),
  );
  const go = (step: number) =>
    setVariant(variants[(index + step + variants.length) % variants.length].key, param);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = document.activeElement as HTMLElement | null;
      if (el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.isContentEditable)) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  if (!import.meta.env.DEV) return null;
  const v = variants[index];
  return (
    <div
      role="toolbar"
      aria-label="Variant switcher"
      className="fixed top-3 left-1/2 z-50 flex -translate-x-1/2 items-center gap-3 rounded-full bg-amber-300 px-3 py-1.5 text-sm font-semibold text-black shadow-lg"
    >
      <button type="button" onClick={() => go(-1)} aria-label="Previous variant" className="px-1">
        ←
      </button>
      <span>{v.name}</span>
      <button type="button" onClick={() => go(1)} aria-label="Next variant" className="px-1">
        →
      </button>
    </div>
  );
}
