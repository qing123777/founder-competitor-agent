# Handoff: Founder Competitor Agent, part 3

> Superseded on 2026-11-15. Most open items below were settled in part 3; the current state is in `GLOSSARY.md`, `docs/features.md`, `docs/problem-statement.md` and `docs/adr/`. Do not re-ask its questions.

## Your first job

Read `CLAUDE.md`. Then ask the user one question: does the flow in `prototypes/founder-flow-prototype.html` look right? It has not been confirmed. Do not recap the project first.

After that, settle the open decisions below one at a time, then update the documents.

## Project in brief

Entry for the AI Agents for Founders Challenge, HETIC 2026. Private repo `qing123777/founder-competitor-agent`. Local `main` has one commit, `6aa7d33`, not pushed. Everything in "Files changed" is uncommitted. Commit only when the user asks.

The submission period opens 2026-11-16 09:00 Paris. `CLAUDE.md` says to create the Devpost entry and invite teammates once it opens. Raise this with the user.

The agent helps early-stage founders who sell AI agent products to other companies. It compares competitors and labels each claim as verified, company-claimed, outdated, conflicting or unknown. The founder decides; the agent never sets a price.

Official rules, read 2026-11-04 with the built-in browser (Devpost blocks WebFetch): https://ai-agents-founders-hetic-26.devpost.com/ and `/rules`. The rule is "at least one human checkpoint", before "any decision or external action". It does not say "every run". Judging: Business value and time saved 25%, Human judgment by design 20%, Agent design and reliability 20%, Frugality and accessibility 15%, User experience 10%, Documentation and responsible AI 10%. There is also a 150 EUR Critical Thinking by Design Award.

Background docs: `GLOSSARY.md`, `docs/problem-statement.md`, `docs/features.md`, `docs/design-notes.md`, `docs/research-summary.md`, `docs/submission-checklist.md`, `docs/adr/`.

## The flow so far (shown in the prototype)

1. The founder describes their product. The agent asks nothing that needs search yet.
2. Agentic RAG searches. During the search it asks direction questions, at most 3 per run, only when the answer changes what gets searched. Recorded in `docs/design-notes.md`.
3. The agent shows a comparison table with labelled claims, plus review cards. The table now also covers product status and company size, not only price and positioning.
4. The founder writes a decision with its reason, or presses "I've reviewed this". Recorded in `docs/features.md`.
5. Mock court: one AI defends the decision and one attacks it. Both may cite only claims in the table, checked in code. The founder judges.
6. A decision record.

Run the prototype tabs 完整流程, 证据一边倒 and 只按按钮. Its companies and prices are made up, and debate text is fixed.

## Decided this session, not yet in the docs

- The mock court debate is the chosen direction ("可以试试看"). Research is in `docs/research-summary.md` under "AI debate with a human judge".
- The comparison table includes product status and company size. `GLOSSARY.md` defines a claim as positioning or pricing only, so it needs updating.

## Proposed, not confirmed by the user

The prototype assumes all of these:

- Narrow the founder's decision to launch pricing: pricing unit and price. Positioning stays only as a table row. The user never answered this directly.
- When evidence is one-sided, the opposing AI reports only attacks the table supports, says plainly when it has no strong case, and lists unknown, conflicting and outdated claims as things to check. This comes from research inference, not from any study.
- Debate needs a typed reason. Pressing the button skips the debate.
- One debate round: one defence, one attack.
- Review cards appear for conflicting and outdated claims only.

## Carried over from part 2, still not in the docs

- Why the agent sets no price: the competition wants the human to keep the decision. This replaces "it does not know the founder's costs or customers" in `docs/adr/0002-no-price-recommendation.md` and `docs/problem-statement.md`.
- A review card shows both differing values side by side, each with its source, type (official or third party) and date.
- On list price, the official page beats a third-party figure: label it verified, with no card. Keeping the third-party figure as a note was an assumption the user did not object to.

Still open, one at a time:

- What a review card asks the founder. The earlier proposal was "Which source do you trust, or do you leave it in doubt?".
- Which claims get a card. Use a real example of what still counts as a conflict now that the official page wins on list price.
- Whether the agent also avoids positioning advice. Recommendation: yes.

Doc-check items to raise when they matter: M12 (personal data in saved pages), M13 (judging usefulness without founders: state it as a known limit), M14 (ADR 0001 is ahead of the working order: mark it provisional), L5 (checker, trap and access state are missing from the glossary), L12 (no detail recorded; re-run `doc-check`).

## Then

Update `docs/problem-statement.md`, `GLOSSARY.md`, `docs/features.md` and the ADRs. Run `doc-check` before leaving the grilling and prototype stages. Then define the claim table and a small golden set. Test debate against a single AI critic on planted flaws, because research shows debate often does not beat one critic.

## Decisions that are easy to get wrong

- No founder access. One team member confirms the golden set, and we say plainly that founder demand cannot be proven.
- No knowledge graph. The user found it too close to an earlier hackathon example, and too complex.
- Never bypass blocks or logins. Label the value unknown, with the reason.
- Runtime may use only open-weight or free-tier models. Never ask for tokens.
- "Zerong et al. (2025)" and "Maune (2026)" could not be found. Do not cite them.
- Ask before touching other repos, making the repo public, or deleting things.
- Check facts in the official rules or sources before stating them. Part 2's handoff wrongly said "every run" needs a human check.

## Files changed this session (uncommitted)

- `docs/design-notes.md`: the direction-question limit.
- `docs/features.md`: button or typed decision.
- `docs/research-summary.md`: the debate research section.
- `prototypes/founder-flow-prototype.html`: new.
- Outside the repo: the `prototype` skill (`C:\Users\Lenovo\.claude\skills\prototype\SKILL.md`, `LOGIC.md`), memory `check-ui-with-real-clicks.md`, and both app copies of the `handoff` skill. The `cache-tax` plugin was uninstalled at user level.

## How to talk to the user

- Reply in Chinese, with names, paths and code in English. When a message has several questions, answer them in a table: question on the left, answer on the right.
- Ask one question at a time. Give one line of context, name the part of the product, give 2 options at most, and say which you recommend.
- Keep it short. Do not restate, use analogies, or add filler. Explain each term.
- The user dictates by voice. Read through transcription errors such as "HDREC" for agentic RAG and "法国队" for founder.
- Before saying a page works, click it with real clicks and read a screenshot after each click.
- The user dislikes options that are small add-ons to the same table. They want the demo to impress the judges.

## Suggested skills

- `anthropic-skills:grill-with-docs`: the current stage. Keep to one short question at a time.
- `anthropic-skills:domain-modeling`: when updating `GLOSSARY.md` and the ADRs.
- `prototype`: if a flow question stays open. Its rules were updated this session.
- `doc-check`: before leaving the grilling and prototype stages.
- `writing-for-agents`: before editing `CLAUDE.md` or a skill.
- The user must type these: `/setup-matt-pocock-skills`, `/to-spec`, `/to-tickets`, `/implement`. The order is in `CLAUDE.md`.
