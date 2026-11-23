import { ArrowUp } from "lucide-react";
import type { FormEvent, ReactNode } from "react";
import { Button } from "@/components/ui/button";

interface Props {
  description: string;
  onDescription: (value: string) => void;
  onSubmit: (e: FormEvent) => void;
  submitLabel: string;
  disabled?: boolean;
  /** Extra fields under the text box. The live app still needs one competitor URL until #11 lands. */
  children?: ReactNode;
}

/** Screen 1: the product description, in a text box pinned to the bottom of the page. No attachments. */
export function Composer({ description, onDescription, onSubmit, submitLabel, disabled, children }: Props) {
  return (
    <form
      onSubmit={onSubmit}
      className="sticky bottom-4 z-[5] mx-auto grid w-full max-w-3xl gap-2 rounded-xl border border-input bg-background p-3 shadow-[0_8px_28px_-10px_oklch(0_0_0/0.18)] focus-within:border-foreground"
    >
      <label htmlFor="description" className="px-1 text-xs font-medium text-muted-foreground">
        Your product and customers
      </label>
      <textarea
        id="description"
        required
        rows={3}
        value={description}
        onChange={(e) => onDescription(e.target.value)}
        placeholder="An AI support agent for SaaS companies with 20-200 staff"
        className="min-h-20 w-full resize-none bg-transparent px-1 text-[0.9375rem] leading-relaxed outline-none placeholder:text-muted-foreground focus-visible:outline-none"
      />
      {children}
      <div className="flex items-center justify-between gap-3 border-t border-border pt-2">
        <p className="px-1 text-xs text-muted-foreground">Say what it does and who pays for it.</p>
        <Button type="submit" disabled={disabled}>
          {submitLabel}
          <ArrowUp aria-hidden="true" />
        </Button>
      </div>
    </form>
  );
}
