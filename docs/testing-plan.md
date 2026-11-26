# Testing plan

How this project tests its code and guards `main`. Agreed with the user on 2026-11-21, before any product code existed.

Each item is **Decided** (follow it) or **Open** (ask the user when you reach it, then record the answer here and mark it Decided).

## Why this exists

Branches that pass their own tests can still break once merged: each branch only tested its own code, never the combination. The fix has two parts. Tests that walk the whole user flow, and a gate that runs every test on the merged code where nobody can skip it. The `tdd` skill's red → green rule is a habit the agent follows. CI is the hard gate.

## Decided

### Tickets and the end-to-end test

1. Cut tickets with `to-tickets` from the spec. The first ticket is a **tracer bullet**: the thinnest slice that runs from the app's entry point to a visible result, plus one end-to-end test for it.
2. Each later ticket that adds a step to the core flow extends that end-to-end test. When the flow changes, the test changes with it.
3. End-to-end tests stay few: one per core user journey. They are separate from the per-ticket tests. The per-ticket tests together still never walk the whole flow.

### Writing tests per ticket

4. Build every ticket with the `tdd` skill: red first, then green, one slice at a time.
5. When a ticket touches the core flow, name the end-to-end flow as one of its seams when confirming seams with the user.
6. Every test sets up and cleans up its own data, so tests pass in any order. Shared test helpers live in one place (for example `conftest.py` in Python), never copied per ticket.

### One check command

7. One command runs every check in this order: lint, typecheck, frontend build, all tests including end-to-end, image build. The frontend build comes before the tests because the end-to-end test serves it (changed 2026-11-22). The command is `uv run python scripts/check.py`.
8. The same command runs locally and in CI. CI calls it; it never keeps its own copy of the steps.

### CI

9. Add `.github/workflows/ci.yml` in the first commit, even with a single test. It runs the check command on every `pull_request` and every push to `main`.
10. Protect `main` on GitHub: the CI check must pass, and the branch must be up to date with `main` before merging ("Require branches to be up to date before merging"). This closes the gap where `main` moves after a PR's CI already passed. Set up 2026-11-23: required check `check`, branches up to date, 1 approval from a code owner (`.github/CODEOWNERS`); admins are not enforced, so the owner can merge their own PRs.

### Batching tickets (decided 2026-11-22)

- Do not open a pull request per ticket. Build each ticket locally with `tdd`, run the check command, commit, and push the working branch. Open one pull request for a batch of tickets when the user asks or the batch is done.
- After every merge into `main`, run the full check command again on the merged code, end-to-end test included, locally and in CI.

### pre-commit hook

11. The pre-commit hook runs only the fast checks: lint and format, a few seconds in total. Tests, end-to-end tests and build run in CI.

### Tools (decided 2026-11-22)

12. Python: `pytest`, `ruff`, `pyright`. React: `Vitest`.
13. The end-to-end test runs in a browser with `Playwright`.
14. Tests run in random order (`pytest-randomly`).
15. No coverage threshold for now; revisit once there is enough code.

## Open: ask the user when you reach these
- **LLM as a judge**: if the product returns AI-generated answers, whether CI scores a fixed question set with a judge model and fails below a pass rate.
