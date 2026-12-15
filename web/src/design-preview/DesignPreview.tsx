// The design preview (#/design-preview/<screen>): the whole flow on stub data, for review before the
// full build. Screens 4 and 5 use the real components; 1-3 are mocks of work still being built.
import { type FormEvent, useMemo, useState } from "react";
import { Composer } from "@/components/Composer";
import { StartIntro } from "@/components/StartIntro";
import { EvidenceMatrix, EvidenceSection } from "@/EvidenceMatrix";
import { cn } from "@/lib/utils";
import { isAfter } from "@/prototype/variant";
import { RunProgress } from "@/RunProgress";
import { RunReview, useResultDetail } from "@/RunReview";
import { RunUsage } from "@/RunUsage";
import { claimsAt, eventsAt, LiveProgress } from "./LiveProgress";
import { ProposalPhase } from "./ProposalPhase";
import { loadStubPage, MATRIX_CLAIMS, PRODUCT_DESCRIPTION, stubReviewApi, usageAt } from "./previewData";
import { COMPETITORS, RUN_END } from "./progressScript";

const SCREENS = [
  { id: "describe", label: "Describe" },
  { id: "competitors", label: "Competitors" },
  { id: "run", label: "Run" },
  { id: "evidence", label: "Evidence" },
  { id: "review", label: "Your review" },
] as const;
type ScreenId = (typeof SCREENS)[number]["id"];

const href = (id: ScreenId) => `#/design-preview/${id}`;

/** The run's five steps. The numbers carry the order, so they stay. */
function Steps({ current }: { current: ScreenId }) {
  const at = SCREENS.findIndex((s) => s.id === current);
  return (
    <nav aria-label="Run steps" className="-mx-4 overflow-x-auto px-4 sm:mx-0 sm:px-0">
      <ol className="flex min-w-max items-center gap-1 text-[0.8125rem]">
        {SCREENS.map((s, i) => (
          <li key={s.id} className="flex items-center gap-1">
            {i > 0 ? <span aria-hidden="true" className="h-px w-4 bg-line-strong sm:w-6" /> : null}
            <a
              href={href(s.id)}
              aria-current={s.id === current ? "step" : undefined}
              className={cn(
                "flex items-center gap-1.5 rounded-md px-2 py-1 no-underline transition-colors hover:bg-secondary",
                i <= at ? "text-ink-strong" : "text-muted-foreground",
                s.id === current && "font-semibold",
              )}
            >
              <span
                className={cn(
                  "grid size-5 place-items-center rounded-full border font-mono text-[10px]",
                  s.id === current
                    ? "border-brand bg-brand text-brand-foreground"
                    : i < at
                      ? "border-ink-strong"
                      : "border-line-strong",
                  s.id === "review" && s.id !== current && "border-2 border-ink-strong",
                )}
              >
                {i + 1}
              </span>
              {s.label}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

function Describe() {
  const [description, setDescription] = useState(PRODUCT_DESCRIPTION);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    window.location.hash = href("competitors");
  };
  return (
    <div className="flex min-h-[60dvh] flex-1 flex-col">
      <StartIntro as="h2" />
      <Composer
        description={description}
        onDescription={setDescription}
        onSubmit={submit}
        submitLabel="Find competitors"
      />
    </div>
  );
}

function Evidence() {
  return (
    <section aria-label="Evidence matrix" className="grid gap-3">
      <div className="grid gap-1">
        <h2 className="text-xl font-semibold tracking-tight text-ink-strong">Evidence matrix</h2>
        <p className="max-w-[70ch] text-[0.8125rem] text-muted-foreground">
          Every value links to the page it came from. Click a bracketed number to see the quote on our saved
          copy, or a label to see why it has that label.
        </p>
      </div>
      <EvidenceMatrix runId="preview" claims={MATRIX_CLAIMS} loadSavedPage={loadStubPage} />
    </section>
  );
}

/** The finished run page in the real app's order: the folded run stage, the review (prices first, the matrix
 * behind the detail switch), and the usage at the end. */
function Review() {
  const api = useMemo(stubReviewApi, []);
  const { detail, setDetail, seeEvidence } = useResultDetail();
  const run = useMemo(() => {
    const startedAt = Date.now() - RUN_END * 1000 - 60_000;
    return {
      ...eventsAt(RUN_END, startedAt),
      claims: claimsAt(RUN_END),
      since: new Date(startedAt + 500).toISOString(), // the search's first step
      until: new Date(startedAt + RUN_END * 1000).toISOString(),
    };
  }, []);
  return (
    <div className="grid gap-8">
      <div className="grid gap-1">
        <h2 className="text-xl font-semibold tracking-tight text-ink-strong">
          {isAfter() ? "What You Asked For" : "Your review"}
        </h2>
        <p className="text-[0.8125rem] text-muted-foreground">{PRODUCT_DESCRIPTION}</p>
      </div>
      <RunProgress
        events={run.events}
        steps={run.steps}
        claims={run.claims}
        competitors={COMPETITORS.map((c) => c.name)}
        done
        finishedAt={run.until}
        loadSavedPage={loadStubPage}
        onSeeEvidence={seeEvidence}
      />
      <RunReview
        runId="preview"
        onOpenRun={() => {}}
        api={api}
        claims={MATRIX_CLAIMS}
        loadSavedPage={loadStubPage}
        evidence={<EvidenceSection runId="preview" claims={MATRIX_CLAIMS} loadSavedPage={loadStubPage} />}
        detail={detail}
        onDetail={setDetail}
      />
      <RunUsage usage={usageAt(400)} since={run.since} until={run.until} />
    </div>
  );
}

export function DesignPreview({ hash }: { hash: string }) {
  const id = (SCREENS.find((s) => hash === href(s.id))?.id ?? "describe") as ScreenId;
  return (
    <div className="flex flex-1 flex-col gap-8">
      <div className="grid gap-4 border-b border-border pb-5">
        <p className="text-xs text-muted-foreground">
          Design preview · stub data, nothing is sent · screens 1-3 are mocks of work in progress
        </p>
        <Steps current={id} />
      </div>
      {id === "describe" ? <Describe /> : null}
      {id === "competitors" ? (
        <ProposalPhase
          onConfirm={() => {
            window.location.hash = href("run");
          }}
        />
      ) : null}
      {id === "run" ? <LiveProgress /> : null}
      {id === "evidence" ? <Evidence /> : null}
      {id === "review" ? <Review /> : null}
    </div>
  );
}
