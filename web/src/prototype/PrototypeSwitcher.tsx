// PROTOTYPE (throwaway, branch prototype-11-13). Floating variant switcher; never shipped.
/// <reference types="vite/client" />
import { useEffect } from "react";

export interface VariantInfo {
  key: string;
  name: string;
}

function setVariant(key: string) {
  const [path, query = ""] = window.location.hash.split("?");
  const params = new URLSearchParams(query);
  params.set("variant", key);
  history.replaceState(null, "", `${path}?${params.toString()}`);
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}

export function PrototypeSwitcher({ variants, current }: { variants: VariantInfo[]; current: string }) {
  const index = Math.max(
    0,
    variants.findIndex((v) => v.key === current),
  );
  const go = (step: number) => setVariant(variants[(index + step + variants.length) % variants.length].key);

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
    <div className="proto-switcher" role="toolbar" aria-label="Variant switcher">
      <button type="button" onClick={() => go(-1)} aria-label="Previous variant">
        ←
      </button>
      <span>
        {v.key} ({v.name})
      </span>
      <button type="button" onClick={() => go(1)} aria-label="Next variant">
        →
      </button>
    </div>
  );
}
