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

7. One command runs every check in this order: lint, typecheck, all tests including end-to-end, build. Name it after the stack's convention (for example `npm run check` or `make check`).
8. The same command runs locally and in CI. CI calls it; it never keeps its own copy of the steps.

### CI

9. Add `.github/workflows/ci.yml` in the first commit, even with a single test. It runs the check command on every `pull_request` and every push to `main`.
10. Protect `main` on GitHub: the CI check must pass, and the branch must be up to date with `main` before merging ("Require branches to be up to date before merging"). This closes the gap where `main` moves after a PR's CI already passed.

### pre-commit hook

11. The pre-commit hook runs only the fast checks: lint and format, a few seconds in total. Tests, end-to-end tests and build run in CI.

## Open: ask the user when you reach these

- **Stack tools**: which test framework, linter and type checker. Ask when setting up the project, if the spec does not fix them.
- **Coverage threshold**: whether CI fails below a coverage level, and at what number. It is the only check that catches new code shipped without tests.
- **Random test order**: whether CI shuffles test order (for example `pytest-randomly`) to catch tests that depend on each other.
- **Browser tests** (for example Playwright): whether to add them, and for which flows. Only for stable flows whose breakage hurts the core experience.
- **LLM as a judge**: if the product returns AI-generated answers, whether CI scores a fixed question set with a judge model and fails below a pass rate.
- **Branch protection availability**: if the repo is private on a free GitHub plan, branch protection may be unavailable. Ask how to proceed before falling back.
