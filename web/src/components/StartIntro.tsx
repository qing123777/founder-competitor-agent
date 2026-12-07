// The start page's heading and promise, with one quiet line on what the company directory covers (#46): the
// agent still works for other products, from web search only.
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
      <p className="text-[0.8125rem] text-muted-foreground">Works best for AI agent products.</p>
    </div>
  );
}
