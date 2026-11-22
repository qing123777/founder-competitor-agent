# Part 8 handoff (2026-11-22)

Next session: build the remaining Module 1 tickets (#3-#16), test-first, starting with the ones #2 unblocked.

## Where things stand
- Stage 1 is done. Decisions are in `docs/design-notes.md`, `docs/features.md`, `docs/problem-statement.md`, `GLOSSARY.md` and `docs/adr/`. Part 7 (`docs/handoffs/part-7.md`) covers the design work and is fully done.
- Spec: issue #1. Tickets: #2-#16, sub-issues of #1 with native blocked-by edges (`docs/agents/issue-tracker.md` says how to read them).
- #2 (tracer bullet) is merged: PR #17, merge commit `e99beda` on `main`. After the merge, the full check passed locally (3 Vitest, 8 pytest including the Playwright end-to-end test). CI on `main` was still running at handoff; confirm it is green with `gh run list --branch main --limit 1`.
- Local branch `main-kyve9g` was fast-forwarded to `origin/main`. Keep working there or on a new branch from `main`.
- Uncommitted at handoff: `docs/testing-plan.md` (the "Batching tickets" rule) and this file. Commit them first.

## Ticket frontier
Startable now (their only blocker, #2, is closed): #3 citation panel, #4 evaluator agent, #8 run limits, #9 real providers, #10 knowledge base, #14 human checkpoint. The rest wait as shown on each issue. Before each ticket, check `docs/ticket-tools-research.md`: it lists the free libraries, APIs and Hermes built-ins per ticket, and their pitfalls.

## How the user wants to work
- Reply in Chinese. ELI5 style: short, plain, and a table when the user asks several questions. Keep identifiers in English.
- Do not open a PR per ticket. Build each ticket locally with `tdd`, run the check, commit (ask first), and push. Open one PR per batch. After every merge, rerun the full check, end-to-end included (`docs/testing-plan.md`, "Batching tickets").
- Before building a feature, look for existing free APIs, libraries or Hermes built-ins first. A subagent may research this and report back.
- Subagents may build tickets in parallel, each on its own branch or worktree.
- Every runtime service must be free with no card (`RULES.md`). Never commit keys.
- Do not delete files on the user's machine to free space; only suggest.

## Machine gotchas (Windows, this laptop)
- Disk C: had about 2-3 GB free and RAM was tight. A large install was once killed for low memory. Use `UV_CONCURRENT_DOWNLOADS=2 UV_CONCURRENT_BUILDS=1 UV_CONCURRENT_INSTALLS=1` for big installs. The biggest win is the user's own `Desktop\FYP\.git` (120 GB, about 49 GB of garbage); this was suggested, not done.
- Postgres for tests is a portable build at `C:\Users\Lenovo\tools\pgsql\bin` (outside the repo). Set `PG_BIN` to it. No Docker locally; CI builds the image.
- Hermes installs only editable from source: `scripts/fetch_hermes.py` puts commit `a3b993b9` in `vendor/hermes-agent` (git-ignored). Its full git history is over 1 GB, so never `git+` it.
- `pg_ctl start` must not capture output (the server keeps the pipes open, so it hangs on Windows). On Linux it needs `-k <datadir>` for the socket. Both are handled in `tests/conftest.py`.
- Hermes first sends a probe request without `messages` to the model URL; the fake LLM in `tests/conftest.py` answers it and does not record it.
- The first Hermes run in a process is slow, about 10-20 s, hence `wait_for` defaults to 120 s.
- Playwright 1.65 needs Chromium build 1255; it was installed with `uv run playwright install chromium --only-shell`.

## Open points to raise when reached
- #4: run NLI on our own server. HF Inference Providers give no free credits, and free hosts may have 512 MB RAM (see the research file). Also compare numbers in code: the quote "$49" must not verify a claim of "$39" (review finding).
- #9 and #5: an unreadable or missing page is stored as access state `blocked`, which is wrong for "no saved page" or "no fetcher". Fix it when real fetching lands.
- #10: claims store `company` text, not `company_id`, until the knowledge base exists.
- #12: Hermes `clarify` adds "(Recommended)" to the first option, which may clash with the no-recommendation rule (ADR 0002).
- #16: free hosts sleep; per-visitor run counts must live in Postgres, not slowapi's memory store. Raise the stateless-HTTP delegation point (`docs/design-notes.md`, Delegation) before deploying.
- NVIDIA free status is unchecked (a Hermes guide says a free period ended in June 2026).
- Delegation is not exercised yet; #4 is the first ticket that must prove `delegate_task` stays non-blocking in the app's mode.

## Suggested skills
- `implement` for each ticket (it drives `tdd` and ends with `code-review`).
- `tdd`, `code-review`, `diagnosing-bugs` for hard failures, `pr` when a batch PR is due.
- `domain-modeling` if a new term comes up; `wait-what` is for the user to call when a reply did not land.
