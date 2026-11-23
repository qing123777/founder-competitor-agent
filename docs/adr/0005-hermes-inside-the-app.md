---
status: accepted
---

# Run Hermes inside the app and stream progress from Postgres

The spec (#1) said the web app should call a separate long-running Hermes server through `/v1/runs` and take its events over SSE. Instead, Hermes runs inside our FastAPI process (decided by the user 2026-11-23). The app is itself a long-running process, so `delegate_task` stays non-blocking there; a test from ticket #4 proves it.

Progress for the live view (#13) is written to Postgres as it happens, and the app streams it to the browser over SSE. A page reload reads the current state back from Postgres.

Why: one process instead of two fits a free host with little memory better, and the code built in tickets #4, #8, #9 and #14 already works this way. The cost: the app does not get Hermes' own `/approval` and `/clarify` endpoints, so direction questions (#12) go through our own API.
