import type { ReactNode } from "react";

/** The product name is not decided yet. Change it here and in index.html's <title>. */
export const PRODUCT_NAME = "[Name]";

interface NavItem {
  href: string;
  label: string;
  current: boolean;
}

/** Top bar across the full width: the wordmark on the left, above the run history sidebar, and the two pages
 * on the right. The page below sets its own width: run pages sit beside the sidebar (`RunHistory`), the others
 * in a centred `PageWidth`. */
export function Shell({ nav, children }: { nav: NavItem[]; children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-10 border-b border-border bg-background/95 backdrop-blur-sm">
        <div className="flex h-16 items-center justify-between gap-4 px-4 sm:px-6">
          <a
            href="#/"
            className="flex items-center gap-2.5 text-lg font-semibold tracking-tight text-ink-strong no-underline"
          >
            <span aria-hidden="true" className="grid size-7 place-items-center rounded-sm bg-brand">
              <span className="size-2.5 rounded-full bg-background" />
            </span>
            {PRODUCT_NAME}
          </a>
          <nav aria-label="Pages" className="flex items-center gap-1">
            {nav.map((item) => (
              <a
                key={item.href}
                href={item.href}
                aria-current={item.current ? "page" : undefined}
                className="rounded-md px-2.5 py-1.5 text-[0.8125rem] text-muted-foreground no-underline transition-colors hover:bg-secondary hover:text-foreground aria-[current=page]:font-semibold aria-[current=page]:text-ink-strong"
              >
                {item.label}
              </a>
            ))}
          </nav>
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
