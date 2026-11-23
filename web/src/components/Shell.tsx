import type { ReactNode } from "react";

/** The product name is not decided yet. Change it here and in index.html's <title>. */
export const PRODUCT_NAME = "[Name]";

interface NavItem {
  href: string;
  label: string;
  current: boolean;
}

/** Top bar: the wordmark slot on the left, the two pages on the right, then the page. */
export function Shell({ nav, children }: { nav: NavItem[]; children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-10 border-b border-border bg-background/95 backdrop-blur-sm">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-4 px-4 sm:px-8 lg:px-12">
          <a
            href="#/"
            className="flex items-center gap-2 text-[0.9375rem] font-bold tracking-tight text-ink-strong no-underline"
          >
            <span aria-hidden="true" className="grid size-6 place-items-center rounded-sm bg-brand">
              <span className="size-2 rounded-full bg-background" />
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
      <main className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col px-4 py-8 sm:px-8 sm:py-10 lg:px-12">
        {children}
      </main>
    </div>
  );
}
