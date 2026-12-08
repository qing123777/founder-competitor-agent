// The start page's heading and promise, with one quiet line on what the agent covers: AI agent products only
// (the owner's decision after #46; another product gets a plain "outside what I cover").
export function StartIntro({ as: Heading = "h1" }: { as?: "h1" | "h2" }) {
  return (
    <div className="mx-auto grid w-full max-w-3xl flex-1 content-center gap-2 py-10 text-center">
      <Heading className="text-2xl font-semibold tracking-tight text-ink-strong">
        What are you pricing?
      </Heading>
      <p className="mx-auto max-w-[68ch] text-muted-foreground">
        Your closest competitors' prices,{" "}
        <strong className="font-semibold text-ink-strong">every claim linked to its source</strong>.{" "}
        <strong className="font-semibold text-ink-strong">No suggested price.</strong>
      </p>
      <p className="text-[0.8125rem] text-muted-foreground">For AI agent products only.</p>
    </div>
  );
}
