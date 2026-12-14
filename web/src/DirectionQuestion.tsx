// A direction question (#12): an agent asks only when the answer changes what it searches next. 2-4 options
// to click, plus "Other" to type. No option is marked as the better one.
import { type FormEvent, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type PendingQuestion, plainError } from "./api";

interface Props {
  question: PendingQuestion;
  /** `other` is true when the founder typed the answer. A failure is shown here, under the options. */
  onAnswer: (answer: string, other: boolean) => Promise<void>;
}

export function DirectionQuestion({ question, onAnswer }: Props) {
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const send = async (answer: string, other: boolean) => {
    setSending(true);
    setError(null);
    try {
      await onAnswer(answer, other);
    } catch (err) {
      setError(plainError(err, "Your answer was not sent: the server did not answer. Try again."));
    } finally {
      setSending(false);
    }
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (text.trim()) send(text.trim(), true);
  };

  return (
    <section
      aria-labelledby="direction-heading"
      className="grid gap-4 rounded-lg border border-l-4 border-brand bg-background p-5 shadow-sm"
    >
      <div className="grid gap-1.5">
        <p className="flex items-center gap-2 text-[0.8125rem] font-medium text-brand-ink">
          <span aria-hidden="true" className="size-2 animate-pulse rounded-full bg-brand" />
          {question.asked_by === "evaluator agent" ? "Asked by the evaluator agent. " : ""}
          The search waits for your answer.
        </p>
        <h2
          id="direction-heading"
          className="max-w-[70ch] text-lg font-semibold tracking-tight text-ink-strong"
        >
          {question.question}
        </h2>
      </div>
      <div className="flex flex-wrap gap-2">
        {question.options.map((option) => (
          <Button
            key={option}
            type="button"
            variant="outline"
            disabled={sending}
            onClick={() => send(option, false)}
            className="hover:border-brand hover:bg-brand-soft hover:text-ink-strong"
          >
            {option}
          </Button>
        ))}
        <Button
          type="button"
          variant="ghost"
          disabled={sending}
          onClick={() => setTyping(true)}
          className="text-brand-ink hover:bg-brand-soft"
        >
          Other
        </Button>
      </div>
      {typing ? (
        <form onSubmit={submit} className="flex max-w-xl gap-2">
          <Input
            aria-label="Your answer"
            value={text}
            maxLength={500}
            onChange={(e) => setText(e.target.value)}
          />
          <Button type="submit" disabled={sending || !text.trim()}>
            Send
          </Button>
        </form>
      ) : null}
      {error ? (
        <p role="alert" className="text-[0.8125rem] text-destructive">
          {error}
        </p>
      ) : null}
    </section>
  );
}
