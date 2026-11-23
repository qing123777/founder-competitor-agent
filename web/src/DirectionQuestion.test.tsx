import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PendingQuestion } from "./api";
import { DirectionQuestion } from "./DirectionQuestion";

const question: PendingQuestion = {
  id: 7,
  question: "Which kind of support agent do you sell?",
  options: ["Chat support agents", "Voice support agents"],
  asked_by: "main agent",
};

function setup(q: PendingQuestion = question) {
  const onAnswer = vi.fn(async () => {});
  render(<DirectionQuestion question={q} onAnswer={onAnswer} />);
  return onAnswer;
}

describe("DirectionQuestion", () => {
  afterEach(cleanup);

  it("shows the question word for word with one button per option, none marked recommended", () => {
    setup();
    expect(screen.getByText("Which kind of support agent do you sell?")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Chat support agents" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Voice support agents" })).toBeTruthy();
    expect(screen.queryByText(/recommended/i)).toBeNull();
  });

  it("answers with one click on an option", () => {
    const onAnswer = setup();
    fireEvent.click(screen.getByRole("button", { name: "Voice support agents" }));
    expect(onAnswer).toHaveBeenCalledWith("Voice support agents", false);
  });

  it("offers Other: type an answer and send it", () => {
    const onAnswer = setup();
    fireEvent.click(screen.getByRole("button", { name: "Other" }));
    fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: "Email triage agents" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(onAnswer).toHaveBeenCalledWith("Email triage agents", true);
  });

  it("does not send an empty Other answer", () => {
    const onAnswer = setup();
    fireEvent.click(screen.getByRole("button", { name: "Other" }));
    expect(screen.getByRole("button", { name: "Send" }).hasAttribute("disabled")).toBe(true);
    expect(onAnswer).not.toHaveBeenCalled();
  });

  it("says when the evaluator agent asked the question", () => {
    setup({ ...question, asked_by: "evaluator agent" });
    expect(screen.getByText(/evaluator agent/)).toBeTruthy();
  });
});
