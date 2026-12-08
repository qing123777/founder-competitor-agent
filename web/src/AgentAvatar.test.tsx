import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { AgentAvatar } from "./AgentAvatar";

describe("AgentAvatar", () => {
  afterEach(cleanup);

  it("draws the main agent with dot eyes and the evaluator agent with glasses, hidden from screen readers", () => {
    const { container } = render(
      <>
        <AgentAvatar agent="main" />
        <AgentAvatar agent="evaluator" />
      </>,
    );
    const [main, evaluator] = container.querySelectorAll<HTMLElement>(".agent-avatar");
    expect(main.getAttribute("aria-hidden")).toBe("true");
    expect(main.querySelectorAll(".agent-eye")).toHaveLength(2);
    expect(main.querySelectorAll("circle")).toHaveLength(2);
    expect(evaluator.querySelectorAll(".agent-eye")).toHaveLength(2);
    expect(evaluator.querySelectorAll("circle")).toHaveLength(4); // two lenses, two pupils
  });

  it("wears a cobalt ring only while busy", () => {
    const { container, rerender } = render(<AgentAvatar agent="main" />);
    const avatar = () => container.querySelector<HTMLElement>(".agent-avatar") as HTMLElement;
    expect(avatar().className).not.toContain("ring-brand");
    expect(avatar().dataset.busy).toBeUndefined();
    rerender(<AgentAvatar agent="main" busy />);
    expect(avatar().className).toContain("ring-brand");
    expect(avatar().dataset.busy).toBe("true");
  });

  it("hops again each time the hop key changes", () => {
    const { container, rerender } = render(<AgentAvatar agent="evaluator" />);
    const first = container.querySelector(".agent-avatar");
    expect(first?.className).not.toContain("animate-agent-hop");
    rerender(<AgentAvatar agent="evaluator" hop={1} />);
    const hopped = container.querySelector(".agent-avatar");
    expect(hopped?.className).toContain("animate-agent-hop");
    rerender(<AgentAvatar agent="evaluator" hop={2} />);
    expect(container.querySelector(".agent-avatar")).not.toBe(hopped); // a new element replays the hop
  });
});
