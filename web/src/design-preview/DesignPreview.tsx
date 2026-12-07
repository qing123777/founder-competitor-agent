// The design preview (#/design-preview/<screen>): the whole flow on stub data, for review before the
// full build. Screens 4 and 5 use the real components; 1-3 are mocks of work still being built.
import { type FormEvent, useMemo, useState } from "react";
import { CompetitorProposal } from "@/CompetitorProposal";
import { Composer } from "@/components/Composer";
import { EvidenceMatrix, EvidenceSection } from "@/EvidenceMatrix";
import { cn } from "@/lib/utils";
import { RunReview } from "@/RunReview";
import { LiveProgress } from "./LiveProgress";
import { ProposalStepsPrototype } from "./ProposalStepsPrototype";
import {
  loadStubPage,
  MATRIX_CLAIMS,
  PRODUCT_DESCRIPTION,
  stubApiProposal,
  stubReviewApi,
} from "./previewData";
import { RunGlowPrototype } from "./RunGlowPrototype";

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
      <div className="mx-auto grid w-full max-w-3xl flex-1 content-center gap-2 py-10 text-center">
        <h2 className="text-2xl font-semibold tracking-tight text-ink-strong">What are you pricing?</h2>
        <p className="mx-auto max-w-[68ch] text-muted-foreground">
          Your closest competitors' prices,{" "}
          <strong className="font-semibold text-ink-strong">every claim linked to its source</strong>.{" "}
          <strong className="font-semibold text-ink-strong">No suggested price.</strong>
        </p>
      </div>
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

function Review() {
  const api = useMemo(stubReviewApi, []);
  return (
    <div className="grid gap-8">
      <div className="grid gap-1">
        <h2 className="text-xl font-semibold tracking-tight text-ink-strong">Your review</h2>
        <p className="text-[0.8125rem] text-muted-foreground">{PRODUCT_DESCRIPTION}</p>
      </div>
      <RunReview
        runId="preview"
        onOpenRun={() => {}}
        api={api}
        claims={MATRIX_CLAIMS}
        loadSavedPage={loadStubPage}
        evidence={<EvidenceSection runId="preview" claims={MATRIX_CLAIMS} loadSavedPage={loadStubPage} />}
      />
    </div>
  );
}

export function DesignPreview({ hash }: { hash: string }) {
  if (hash === "#/design-preview/run-glow") return <RunGlowPrototype />;
  if (hash === "#/design-preview/steps") {
    return (
      <div className="flex flex-1 flex-col gap-8">
        <ProposalStepsPrototype />
      </div>
    );
  }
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
        <CompetitorProposal
          proposal={stubApiProposal()}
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
