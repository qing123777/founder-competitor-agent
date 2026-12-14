# Product

<!-- impeccable:product-schema 1 -->

Written by an agent from the repo docs and the owner's UI brief of 2026-11-23, without an interview. Every
fact below comes from `docs/problem-statement.md`, `docs/adr/` or that brief; nothing is invented. Correct
anything that is wrong.

## Platform

web

## Users

Early-stage founders who sell AI agent products to other companies, setting their launch pricing (the pricing
unit and the price). They check competitors first, usually alone and in one sitting, on a laptop; some will
read results on a phone.

## Product Purpose

Help the founder decide launch pricing faster than checking competitor sites by hand, while the founder keeps
the decision. The agent finds the closest competitors, reads their pricing pages, and labels every claim with
its source. Success: the founder trusts what they see because every value can be traced to a quote on a saved
page.

## Positioning

Evidence, not advice. Every claim carries one of five labels (verified, company-claimed, outdated,
conflicting, unknown) and a citation to our saved copy of the page, and a second agent (the evaluator agent)
checks each claim before it is labelled. The agent never recommends a price (ADR 0002).

## Operating Context

One run, in order: describe the product → review and confirm the competitors (#11, the human checkpoint) →
watch the main agent and the evaluator agent work (#13) → read the evidence matrix with its citation side
panel (#3) → answer review cards and ask follow-ups. The
hackathon demo video must show the competitor-confirmation checkpoint.

## Capabilities and Constraints

- No price recommendation and no positioning advice anywhere in the UI (ADR 0002).
- The competitor-confirmation checkpoint must be obvious on screen.
- The five labels each need a distinct, accessible treatment, not colour alone.
- Runtime AI is open-weight or free tier only (hackathon rule).
- Frontend: React 18, Vite, Tailwind CSS 4, shadcn/ui components (owner's decision, 2026-11-23).
- Name: Scout (decided 2026-12-15). Logo: an owl looking through a magnifying glass, `web/public/scout-logo.svg`, chosen by the owner; its brown and cream are the logo's own colours, not UI accents.

## Brand Commitments

From the owner's brief: minimalist, white background, black and dark grey for text and emphasis; calm,
evidence-first, reliable. On 2026-11-23 the owner asked for some colour and picked cobalt blue as the one
accent (action, selection and the current step), over teal and indigo options.

## Evidence on Hand

No customers, testimonials or benchmarks yet. Competitor names in mocks stand for web-search finds; prices
and quotes in the design preview are invented stub data and say so.

## Product Principles

1. Every value shows where it came from.
2. Say "unknown" rather than guess.
3. The founder decides; the agent never names a price.
4. Show the agents' work, so the founder can check it.

## Accessibility & Inclusion

Labels and states never rely on colour alone. Keyboard and screen-reader access for every control; motion
respects `prefers-reduced-motion`.
