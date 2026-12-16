import type { ReactNode } from "react";

/** The product name (decided 2026-12-15). Also in index.html's <title>; the logo is public/scout-logo.svg. */
export const PRODUCT_NAME = "Scout";

/** Top bar across the full width: the wordmark, above the run history sidebar. "New run" lives only in the
 * sidebar, so the bar has no page links (2026-12-16). The page below sets its own width: run pages sit beside the sidebar (`RunHistory`), the others
 * in a centred `PageWidth`. */
export function Shell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-10 border-b border-border bg-background/95 backdrop-blur-sm">
        <div className="flex h-16 items-center gap-4 px-4 sm:px-6">
          <a
            href="#/"
            className="flex items-center gap-2.5 text-lg font-semibold tracking-tight text-ink-strong no-underline"
          >
            <img src="/scout-logo.svg" alt="" aria-hidden="true" className="size-8" />
            {PRODUCT_NAME}
          </a>
        </div>
      </header>
      <main className="flex w-full flex-1 flex-col">{children}</main>
    </div>
  );
}

/** A page without the run history: centred, up to 1440 px wide. */
export function PageWidth({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col px-4 py-8 sm:px-8 sm:py-10 lg:px-12">
      {children}
    </div>
  );
}
