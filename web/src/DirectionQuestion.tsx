// A direction question (#12): an agent asks only when the answer changes what it searches next. 2-4 options
// to click, plus "Other" to type. No option is marked as the better one.
import { type FormEvent, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { PendingQuestion } from "./api";

interface Props {
  question: PendingQuestion;
  /** `other` is true when the founder typed the answer. */
  onAnswer: (answer: string, other: boolean) => Promise<void>;
}

export function DirectionQuestion({ question, onAnswer }: Props) {
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);

  const send = async (answer: string, other: boolean) => {
    setSending(true);
    try {
      await onAnswer(answer, other);
    } finally {
      setSending(false);
    }
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (text.trim()) send(text.trim(), true);
  };

  return (
    <section aria-labelledby="direction-heading" className="grid gap-3 rounded-lg border border-border p-4">
      <div className="grid gap-1">
        <h2 id="direction-heading" className="text-base font-semibold text-ink-strong">
          {question.question}
        </h2>
        <p className="text-xs text-muted-foreground">
          {question.asked_by === "evaluator agent" ? "Asked by the evaluator agent. " : ""}
          The search waits for your answer.
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        {question.options.map((option) => (
          <Button
            key={option}
            type="button"
            variant="outline"
            disabled={sending}
            onClick={() => send(option, false)}
          >
            {option}
          </Button>
        ))}
        <Button type="button" variant="ghost" disabled={sending} onClick={() => setTyping(true)}>
          Other
        </Button>
      </div>
      {typing ? (
        <form onSubmit={submit} className="flex gap-2">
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
    </section>
  );
}
