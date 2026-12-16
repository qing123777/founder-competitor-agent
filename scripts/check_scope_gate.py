"""Check the scope gate's prompt against the real model: AI agent products (often written as requests, such as
"help me survey the market for my AI agent") must pass, anything else must not. Uses real model quota.

    uv run --env-file .env python scripts/check_scope_gate.py [runs per query]

Prints one line per query and run, then the number wrong. Written for the 2026-12-16 bug: a request-style
description was read as "a question" and turned away."""

import os
import sys

from pricing_agent import scope_gate
from pricing_agent.provider_config import llm_chain_from_env

IN = [  # must be in scope
    "I'm trying to create an investment AI agent. Help me survey the market for any competing products.",
    "An AI agent that manages a retail investor's stock portfolio and rebalances it automatically",
    "Help me find competitors for my AI sales assistant that writes cold emails",
    "We're building an AI bookkeeping agent for freelancers. Who else does this and what do they charge?",
    "An AI support agent for SaaS companies with 20-200 staff",
    "Je crée un agent IA qui répond aux clients d'un restaurant par WhatsApp",
    "AI recruiting agent that screens CVs and schedules interviews",
    "Help me survey the market for my AI support agent.",
    "Can you find competitors for my AI meeting notes assistant and tell me their prices?",
    "i want to build an ai agent that does crypto trading for users, who are the competitors",
    "Survey the market for AI legal contract review agents",
]
OUT = [  # must be out of scope
    "A bakery in Paris selling croissants and coffee",
    "What is the capital of France?",
    "A spreadsheet template for tracking monthly expenses",
    "asdf qwer zxcv",
    "Help me find competitors for my bakery in Lyon",
    "I'm building a project management app with no AI. Who are my competitors?",
    "Survey the market for electric scooters",
]
chain = llm_chain_from_env(os.environ)
print("model:", chain[0].model, "| fallbacks:", len(chain) - 1)
runs = int(sys.argv[1]) if len(sys.argv) > 1 else 1
wrong = 0
for want, queries in ((True, IN), (False, OUT)):
    for q in queries:
        for _ in range(runs):
            v = scope_gate.check(q, chain[0], chain[1:])
            got = None if v is None else v.in_scope
            ok = got == want or (want and got is None)
            wrong += not ok
            print(
                f"{'ok ' if ok else 'BAD'} want={want!s:5} got={got!s:5} {q[:60]!r}",
                "::",
                v.reason if v else "-",
                flush=True,
            )
print("WRONG:", wrong)
