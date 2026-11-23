// PROTOTYPE (throwaway, branch prototype-checkpoint). Three checkpoint looks, picked by ?variant= in the hash:
// A = inline black panel -> white receipt card (as built), B = sticky black bar -> paper receipt slip,
// C = sticky side column with sign-off steps -> stamped receipt in the column.
import { Check, CircleCheck, PenLine, UserRound } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { CheckIn } from "../api";

export const CHECKPOINT_VARIANTS = [
  { key: "A", name: "Panel at the end" },
  { key: "B", name: "Bar stuck to the bottom" },
  { key: "C", name: "Side column" },
];

export function currentVariant(): string {
  const query = window.location.hash.split("?")[1] ?? "";
  return new URLSearchParams(query).get("variant") ?? "C";
}

export const PALETTES = [
  { key: "ink", name: "Ink (no colour)" },
  { key: "cobalt", name: "Cobalt blue" },
  { key: "teal", name: "Deep teal" },
  { key: "indigo", name: "Indigo on warm paper" },
];

export function currentPalette(): string {
  const query = window.location.hash.split("?")[1] ?? "";
  return new URLSearchParams(query).get("palette") ?? "cobalt";
}

interface Props {
  followUps: ReactNode;
  checkpoint: CheckIn | null;
  onCheckIn: (decision: string | null) => Promise<void>;
}

function useSave(onCheckIn: Props["onCheckIn"]) {
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const save = async (value: string | null) => {
    setBusy(true);
    try {
      await onCheckIn(value);
      setEditing(false);
    } finally {
      setBusy(false);
    }
  };
  return { busy, editing, setEditing, save };
}

const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

// ---------- B: a black bar stuck to the bottom of the screen; done, a paper receipt slip ----------

export function CheckpointBarLayout({ followUps, checkpoint, onCheckIn }: Props) {
  const { busy, editing, setEditing, save } = useSave(onCheckIn);
  const [decision, setDecision] = useState("");
  const open = !checkpoint || editing;

  return (
    <div className="grid gap-10 pb-40">
      {followUps}
      {open ? (
        <section
          aria-label="Human checkpoint"
          className="fixed inset-x-0 bottom-0 z-40 bg-ink-strong text-primary-foreground shadow-[0_-12px_32px_-12px_oklch(0_0_0/0.45)] [&_*:focus-visible]:outline-white"
        >
          <div className="mx-auto grid max-w-6xl gap-3 px-4 py-4 sm:px-6">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <h2 className="flex items-center gap-2 text-sm font-semibold">
                <UserRound aria-hidden="true" className="size-4" strokeWidth={2.25} />
                Your review ends the run
              </h2>
              <p className="text-xs text-primary-foreground/70">The agent never suggests a price.</p>
            </div>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input
                aria-label="Your decision (optional)"
                value={decision}
                onChange={(e) => setDecision(e.target.value)}
                placeholder="Your decision (optional): price per resolved ticket, because…"
                className="flex-1 border-white/25 bg-white/[0.06] text-primary-foreground placeholder:text-primary-foreground/60"
              />
              <div className="flex gap-2">
                <Button
                  type="button"
                  disabled={busy}
                  onClick={() => save(decision.trim() || null)}
                  className="flex-1 bg-primary-foreground text-ink-strong hover:bg-primary-foreground/90"
                >
                  <CircleCheck aria-hidden="true" />
                  {decision.trim() ? "Save and end" : "I've reviewed this"}
                </Button>
              </div>
            </div>
          </div>
        </section>
      ) : (
        <section
          aria-label="Human checkpoint"
          className="mx-auto w-full max-w-sm animate-drop-in bg-background font-mono text-[0.8125rem] text-ink-strong"
        >
          <div
            aria-hidden="true"
            className="h-2 bg-[linear-gradient(135deg,transparent_50%,var(--color-line-strong)_50%),linear-gradient(225deg,transparent_50%,var(--color-line-strong)_50%)] bg-[length:12px_8px] opacity-60"
          />
          <div className="grid gap-3 border-x border-line-strong px-5 py-5">
            <p className="text-center text-xs font-semibold tracking-[0.2em]">HUMAN CHECKPOINT</p>
            <hr className="border-dashed border-line-strong" />
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5">
              <dt className="text-muted-foreground">Reviewed</dt>
              <dd className="text-right">{when(checkpoint.reviewed_at)}</dd>
              <dt className="text-muted-foreground">Run</dt>
              <dd className="text-right">ended</dd>
              <dt className="text-muted-foreground">Price suggested</dt>
              <dd className="text-right">none</dd>
            </dl>
            <hr className="border-dashed border-line-strong" />
            <p className="text-muted-foreground">Your decision</p>
            <p className="font-sans text-sm font-semibold">
              {checkpoint.decision ?? "No decision recorded."}
            </p>
            <hr className="border-dashed border-line-strong" />
            <button
              type="button"
              className="justify-self-center text-xs underline underline-offset-4"
              onClick={() => {
                setDecision(checkpoint.decision ?? "");
                setEditing(true);
              }}
            >
              Change my decision
            </button>
          </div>
          <div
            aria-hidden="true"
            className="h-2 rotate-180 bg-[linear-gradient(135deg,transparent_50%,var(--color-line-strong)_50%),linear-gradient(225deg,transparent_50%,var(--color-line-strong)_50%)] bg-[length:12px_8px] opacity-60"
          />
        </section>
      )}
    </div>
  );
}

// ---------- C: a side column with sign-off steps; done, a stamped receipt in the same column ----------

export function CheckpointAsideLayout({ followUps, checkpoint, onCheckIn }: Props) {
  const { busy, editing, setEditing, save } = useSave(onCheckIn);
  const [decision, setDecision] = useState("");
  const open = !checkpoint || editing;

  return (
    <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_380px] xl:gap-16">
      <div className="order-2 lg:order-1">{followUps}</div>
      <aside className="order-1 lg:sticky lg:top-6 lg:order-2">
        {open ? (
          <section
            aria-label="Human checkpoint"
            className="grid gap-5 rounded-xl bg-brand p-6 text-brand-foreground shadow-[0_16px_40px_-16px_color-mix(in_oklch,var(--brand)_70%,transparent)] [&_*:focus-visible]:outline-white"
          >
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <UserRound aria-hidden="true" className="size-5" strokeWidth={2.25} />
              Your sign-off
            </h2>
            <ol className="grid gap-4 text-[0.9375rem]">
              <li className="flex gap-3">
                <span className="grid size-6 shrink-0 place-items-center rounded-full bg-brand-foreground text-brand">
                  <Check aria-hidden="true" className="size-3.5" strokeWidth={3} />
                </span>
                <span className="pt-0.5">
                  Check the evidence matrix.{" "}
                  <a
                    href="#/design-preview/evidence"
                    className="text-brand-foreground underline decoration-current underline-offset-4"
                  >
                    Open it
                  </a>
                </span>
              </li>
              <li className="grid gap-2">
                <span className="flex gap-3">
                  <span className="grid size-6 shrink-0 place-items-center rounded-full border border-white/40 font-mono text-xs">
                    2
                  </span>
                  <span className="pt-0.5">
                    Write your decision <span className="text-brand-foreground/75">(optional)</span>
                  </span>
                </span>
                <Textarea
                  aria-label="Your decision (optional)"
                  rows={3}
                  value={decision}
                  onChange={(e) => setDecision(e.target.value)}
                  placeholder="Price per resolved ticket, because…"
                  className="border-white/30 bg-white/[0.08] text-brand-foreground placeholder:text-brand-foreground/70"
                />
              </li>
              <li className="grid gap-2">
                <span className="flex gap-3">
                  <span className="grid size-6 shrink-0 place-items-center rounded-full border border-white/40 font-mono text-xs">
                    3
                  </span>
                  <span className="pt-0.5">Sign off. The run ends; the agent never suggests a price.</span>
                </span>
                <Button
                  type="button"
                  disabled={busy}
                  onClick={() => save(decision.trim() || null)}
                  className="h-10 w-full bg-brand-foreground text-brand hover:bg-brand-foreground/90"
                >
                  <PenLine aria-hidden="true" />
                  Sign off
                </Button>
              </li>
            </ol>
          </section>
        ) : (
          <section
            aria-label="Human checkpoint"
            className="relative grid animate-drop-in gap-4 overflow-hidden rounded-xl border border-line-strong bg-card p-6"
          >
            <div
              aria-hidden="true"
              className="absolute top-4 right-4 grid size-16 rotate-[-12deg] place-items-center rounded-full border-2 border-brand text-center font-mono text-[9px] leading-tight font-bold tracking-wider text-brand-ink"
            >
              SIGNED
              <br />
              OFF
            </div>
            <div className="grid gap-1 pr-20">
              <h2 className="text-lg font-semibold text-ink-strong">Human checkpoint: signed off</h2>
              <time dateTime={checkpoint.reviewed_at} className="font-mono text-xs text-muted-foreground">
                {when(checkpoint.reviewed_at)}
              </time>
            </div>
            <div className="grid gap-1 border-t border-border pt-4">
              <p className="text-xs text-muted-foreground">Your decision</p>
              <p className="font-semibold text-ink-strong">
                {checkpoint.decision ?? "No decision recorded."}
              </p>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="w-fit"
              onClick={() => {
                setDecision(checkpoint.decision ?? "");
                setEditing(true);
              }}
            >
              Change my decision
            </Button>
          </section>
        )}
      </aside>
    </div>
  );
}
