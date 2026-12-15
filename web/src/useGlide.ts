// FLIP motion for the run's pipeline stage (#41): each element marked `data-glide="<key>"` glides from where
// the element with the same key was before to where it is now, even when it moved to another parent (React
// mounts a new element there). A long move lifts and settles (a slight scale and a deeper shadow half-way);
// short moves, such as neighbours closing a gap, just glide. An element marked `data-glide-fade` also fades in
// as it lands. A new element pops in. Nothing moves under prefers-reduced-motion, or where the browser has no
// Web Animations (the tests' jsdom). It measures only when `layout` (a short key of where each slip is)
// changes, not on every render.
import { type RefObject, useEffect, useLayoutEffect, useRef } from "react";
import { isAfter } from "@/prototype/variant";

/** The `--ease-glide` token in styles.css, used when it cannot be read. */
const EASE = "cubic-bezier(0.22, 1, 0.36, 1)";
/** A slip's long glide; the one longer move DESIGN.md allows. Short moves take 60% of it. */
export const GLIDE_MS = 760;
const FAR_PX = 140;
const REST = "0 4px 14px -8px rgb(0 0 0 / 0.25)";
const LIFTED = "0 22px 36px -16px rgb(0 0 0 / 0.35)";

const reduced = () =>
  typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Where an element sits in the layout, without the transforms of a glide under way: measuring its moving
 * box would start a glide back. */
function layoutAt(el: HTMLElement): { x: number; y: number } {
  let x = 0;
  let y = 0;
  for (let e: HTMLElement | null = el; e; e = e.offsetParent as HTMLElement | null) {
    x += e.offsetLeft;
    y += e.offsetTop;
  }
  return { x, y };
}

export function useGlide(root: RefObject<HTMLElement | null>, layout: string): void {
  const last = useRef<Map<string, { x: number; y: number }> | null>(null);
  const running = useRef(new Set<Animation>());

  // Stop every glide when the stage goes away (the run ends and it folds to one line).
  useEffect(() => {
    const glides = running.current;
    return () => {
      for (const glide of glides) glide.cancel();
      glides.clear();
    };
  }, []);

  // biome-ignore lint/correctness/useExhaustiveDependencies: `layout` says when slips moved; nothing else does.
  useLayoutEffect(() => {
    const box = root.current;
    if (!box) return;
    const base = layoutAt(box);
    const now = new Map<string, { x: number; y: number }>();
    const still = reduced();
    const ease = getComputedStyle(box).getPropertyValue("--ease-glide").trim() || EASE;
    const track = (node: HTMLElement, glide: Animation) => {
      running.current.add(glide);
      const settle = () => {
        running.current.delete(glide);
        if (node.getAnimations().length === 0) {
          node.style.position = "";
          node.style.zIndex = "";
        }
      };
      glide.onfinish = settle;
      glide.oncancel = settle;
    };
    for (const node of box.querySelectorAll<HTMLElement>("[data-glide]")) {
      const key = node.dataset.glide;
      if (!key || !node.offsetWidth) continue;
      const own = layoutAt(node);
      const at = { x: own.x - base.x, y: own.y - base.y };
      now.set(key, at);
      if (still || last.current === null || typeof node.animate !== "function") continue;
      const was = last.current.get(key);
      if (!was) {
        const pop = [
          { opacity: 0, transform: "translateY(-6px)" },
          { opacity: 1, transform: "none" },
        ];
        track(node, node.animate(pop, { duration: 240, easing: ease }));
        continue;
      }
      const dx = was.x - at.x;
      const dy = was.y - at.y;
      if (Math.abs(dx) < 1 && Math.abs(dy) < 1) continue;
      const far = Math.hypot(dx, dy) > FAR_PX;
      const fade = "glideFade" in node.dataset;
      const from = `translate(${dx}px, ${dy}px)`;
      for (const old of node.getAnimations()) old.cancel();
      node.style.position = "relative";
      node.style.zIndex = far ? "10" : "1";
      const frames: Keyframe[] = far
        ? [
            { transform: from, boxShadow: REST, opacity: fade ? 1 : undefined },
            {
              transform: `translate(${dx * 0.45}px, ${dy * 0.45}px) scale(1.045)`,
              boxShadow: LIFTED,
              offset: 0.45,
            },
            { transform: "none", boxShadow: REST, opacity: 1 },
          ]
        : [
            { transform: from, opacity: fade ? 0.4 : 1 },
            { transform: "none", opacity: 1 },
          ];
      const glide = node.animate(
        frames.map((f) => Object.fromEntries(Object.entries(f).filter(([, v]) => v !== undefined))),
        { duration: (far ? GLIDE_MS : GLIDE_MS * 0.6) * (isAfter() ? 1.7 : 1), easing: ease },
      );
      track(node, glide);
    }
    last.current = now;
  }, [layout]);
}
