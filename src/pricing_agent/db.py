"""Postgres storage. All run state lives here, never only in memory, so a sleeping host loses nothing."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import cast

import psycopg
from psycopg.rows import DictRow, dict_row

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id UUID PRIMARY KEY,
    session_id TEXT NOT NULL,
    product_description TEXT NOT NULL,
    status TEXT NOT NULL,  -- checked by runs_status_check below
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS runs_session ON runs (session_id);

CREATE TABLE IF NOT EXISTS sources (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('official', 'third-party', 'archived copy')),
    access_state TEXT NOT NULL
        CHECK (access_state IN ('readable', 'javascript only', 'blocked', 'contact sales', 'unreachable')),
    read_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Databases made before 'unreachable' existed keep the old check; replace it.
ALTER TABLE sources DROP CONSTRAINT IF EXISTS sources_access_state_check;
ALTER TABLE sources ADD CONSTRAINT sources_access_state_check
    CHECK (access_state IN ('readable', 'javascript only', 'blocked', 'contact sales', 'unreachable'));

CREATE TABLE IF NOT EXISTS saved_pages (
    id BIGSERIAL PRIMARY KEY,
    source_id BIGINT NOT NULL UNIQUE REFERENCES sources (id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    text TEXT NOT NULL,
    raw_html TEXT NOT NULL,
    read_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS claims (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    company TEXT NOT NULL,
    plan TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL CHECK (kind IN ('price', 'included', 'basic')),
    value_text TEXT NOT NULL,
    amount NUMERIC,
    currency TEXT,
    unit TEXT,
    billing TEXT,
    quote TEXT NOT NULL DEFAULT '',
    source_id BIGINT NOT NULL REFERENCES sources (id),
    -- Empty until the evaluator agent has checked the claim.
    label TEXT CHECK (label IN ('verified', 'company-claimed', 'outdated', 'conflicting', 'unknown')),
    reason TEXT,
    quote_found BOOLEAN,
    numbers_match BOOLEAN,
    nli_score REAL,
    value_in_quote BOOLEAN,
    rounds_used INTEGER NOT NULL DEFAULT 1,
    replaces_id BIGINT REFERENCES claims (id),
    founder_pick BIGINT REFERENCES sources (id)
);
CREATE INDEX IF NOT EXISTS claims_run ON claims (run_id);
-- Databases made before the evaluator agent (ticket #4).
ALTER TABLE claims ALTER COLUMN label DROP NOT NULL;
ALTER TABLE claims ALTER COLUMN reason DROP NOT NULL;
ALTER TABLE claims ADD COLUMN IF NOT EXISTS quote_found BOOLEAN;
ALTER TABLE claims ADD COLUMN IF NOT EXISTS numbers_match BOOLEAN;
ALTER TABLE claims ADD COLUMN IF NOT EXISTS nli_score REAL;
-- The value was word for word in the quote, so no NLI model was asked (2026-12-15).
ALTER TABLE claims ADD COLUMN IF NOT EXISTS value_in_quote BOOLEAN;
-- Run records (ticket #8): what each run used of its limits; empty while it runs.
ALTER TABLE runs ADD COLUMN IF NOT EXISTS run_seconds REAL;
ALTER TABLE runs ADD COLUMN IF NOT EXISTS tool_calls INTEGER;
ALTER TABLE runs ADD COLUMN IF NOT EXISTS direction_questions INTEGER NOT NULL DEFAULT 0;
-- Why the run stopped early ("Time limit reached", "Tool call limit reached"), or empty.
ALTER TABLE runs ADD COLUMN IF NOT EXISTS limit_reached TEXT;
-- Label rules (ticket #5): the date a page says it was updated (an archived copy: the day it was taken),
-- empty when it states none; and, on an outdated claim, the claim that replaces it.
ALTER TABLE sources ADD COLUMN IF NOT EXISTS page_date DATE;
ALTER TABLE claims ADD COLUMN IF NOT EXISTS replaced_by_id BIGINT REFERENCES claims (id);
-- The founder said a review card's values do not conflict ("Not a real conflict", ADR 0009); empty otherwise.
ALTER TABLE claims ADD COLUMN IF NOT EXISTS founder_dismissed BOOLEAN;

CREATE TABLE IF NOT EXISTS provider_switches (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('llm', 'search', 'fetch')),
    from_provider TEXT NOT NULL,
    to_provider TEXT NOT NULL,
    reason TEXT NOT NULL,
    at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS provider_switches_run ON provider_switches (run_id);

-- Competitor proposal (ticket #11): a run started from a description alone waits for the founder to confirm
-- its competitors before any price search.
ALTER TABLE runs DROP CONSTRAINT IF EXISTS runs_status_check;
ALTER TABLE runs ADD CONSTRAINT runs_status_check
    CHECK (status IN ('proposing', 'awaiting_confirmation', 'running', 'done', 'failed'));
-- The knowledge base was removed (2026-12-14): drop its tables and the columns that pointed into it.
ALTER TABLE claims DROP COLUMN IF EXISTS company_id;
DROP TABLE IF EXISTS kb_tags, kb_facts, kb_companies;

CREATE TABLE IF NOT EXISTS proposals (
    run_id UUID PRIMARY KEY REFERENCES runs (id) ON DELETE CASCADE,
    product_tags JSONB NOT NULL,
    competitors JSONB NOT NULL,  -- ranked, as shown to the founder
    note TEXT,  -- shown when no competitor could be proposed
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE proposals ADD COLUMN IF NOT EXISTS search_expansion_status TEXT NOT NULL DEFAULT 'idle';
ALTER TABLE proposals ADD COLUMN IF NOT EXISTS search_expansion_error TEXT;
ALTER TABLE proposals ADD COLUMN IF NOT EXISTS search_expansion_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE proposals ADD COLUMN IF NOT EXISTS search_expansion_added INTEGER NOT NULL DEFAULT 0;
-- Outside scope: not an AI agent product, by the scope gate or the main agent (ADR 0010).
ALTER TABLE proposals ADD COLUMN IF NOT EXISTS outside_scope BOOLEAN NOT NULL DEFAULT false;

-- The competitors the founder confirmed, in order; the price search reads only these.
CREATE TABLE IF NOT EXISTS run_competitors (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    pricing_url TEXT NOT NULL,
    -- 'knowledge base' only on runs from before the knowledge base was removed.
    origin TEXT NOT NULL CHECK (origin IN ('knowledge base', 'web search', 'founder')),
    UNIQUE (run_id, position)
);
ALTER TABLE run_competitors DROP COLUMN IF EXISTS kb_id;

-- Direction questions asked in a run (ticket #11 records the competitor confirmation; #12 adds the rest).
CREATE TABLE IF NOT EXISTS direction_questions (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    question TEXT NOT NULL,
    options JSONB NOT NULL DEFAULT '[]',
    answer JSONB,
    changed_search BOOLEAN,  -- empty until answered
    asked_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    answered_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS direction_questions_run ON direction_questions (run_id);
-- Ticket #12: who asked, what they would have done without asking, whether the answer was typed.
ALTER TABLE direction_questions ADD COLUMN IF NOT EXISTS asked_by TEXT NOT NULL DEFAULT 'main agent';
ALTER TABLE direction_questions ADD COLUMN IF NOT EXISTS claim_id BIGINT;
ALTER TABLE direction_questions ADD COLUMN IF NOT EXISTS default_option TEXT;
ALTER TABLE direction_questions ADD COLUMN IF NOT EXISTS other BOOLEAN NOT NULL DEFAULT false;

-- Live progress (ticket #13): one row per step an agent takes with a claim, with its plain caption.
CREATE TABLE IF NOT EXISTS progress_events (
    id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    claim_id BIGINT NOT NULL REFERENCES claims (id) ON DELETE CASCADE,
    step TEXT NOT NULL CHECK (step IN ('found', 'handed', 'checking', 'sentback', 'labelled')),
    caption TEXT NOT NULL,
    label TEXT,
    at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS progress_events_run ON progress_events (run_id, id);

-- What a plan includes (ticket #7): which kind of inclusion an `included` claim is. A number (usage included
-- in a paid plan, a free quota, a seat limit) has an amount and unit; a feature is one line of text.
ALTER TABLE claims ADD COLUMN IF NOT EXISTS inclusion TEXT
    CHECK (inclusion IN ('usage', 'free quota', 'seats', 'feature'));

-- Progress while the main agent proposes competitors (ticket #32): run-level steps with no claim. Each tool
-- call is two events, `tool_start` and `tool_done` (or `tool_failed`), joined by `tool_call` (the n-th call
-- of the run).
-- Live steps while it searches and checks (ticket #41): `competitor` names the competitor a step or a claim
-- event belongs to (its confirmed name, or its page's host; None on the proposal's steps), and
-- `competitor_done` says one competitor's search has ended, its caption how ("Done", or why it was not
-- checked). The constraints are kept here, in one place: adding them again further down would fail on rows
-- that use the newer steps.
ALTER TABLE progress_events ALTER COLUMN claim_id DROP NOT NULL;
ALTER TABLE progress_events ADD COLUMN IF NOT EXISTS tool_call INTEGER;
ALTER TABLE progress_events ADD COLUMN IF NOT EXISTS competitor TEXT;
ALTER TABLE claims ADD COLUMN IF NOT EXISTS competitor TEXT;  -- the competitor whose search recorded it
ALTER TABLE progress_events DROP CONSTRAINT IF EXISTS progress_events_step_check;
ALTER TABLE progress_events ADD CONSTRAINT progress_events_step_check
    CHECK (step IN (
        'found', 'handed', 'checking', 'sentback', 'labelled', 'tool_start', 'tool_done', 'tool_failed',
        'competitor_done'
    ));
ALTER TABLE progress_events DROP CONSTRAINT IF EXISTS progress_events_claim_or_tool_call;
ALTER TABLE progress_events ADD CONSTRAINT progress_events_claim_or_tool_call CHECK (
    CASE WHEN step IN ('tool_start', 'tool_done', 'tool_failed')
         THEN claim_id IS NULL AND tool_call IS NOT NULL
         WHEN step = 'competitor_done'
         THEN claim_id IS NULL AND tool_call IS NULL AND competitor IS NOT NULL
         ELSE claim_id IS NOT NULL AND tool_call IS NULL END
);

-- Usage per run (ticket #43, `usage.py`): model requests and tokens per model, tool calls per tool, and calls
-- to outside services, each added as it happens. A follow-up's model calls count to its run.
CREATE TABLE IF NOT EXISTS run_usage (
    run_id UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('model', 'tool', 'service')),
    name TEXT NOT NULL,
    calls BIGINT NOT NULL DEFAULT 0,
    input_tokens BIGINT NOT NULL DEFAULT 0,
    output_tokens BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (run_id, kind, name)
);
"""


class Database:
    def __init__(self, url: str) -> None:
        self.url = url

    @contextmanager
    def connect(self) -> Iterator[psycopg.Connection[DictRow]]:
        # psycopg 3.3's overloads on Python 3.14 do not match row_factory, so the type is stated here.
        conn = cast(
            "psycopg.Connection[DictRow]",
            psycopg.connect(self.url, row_factory=dict_row),  # pyright: ignore[reportArgumentType, reportCallIssue]
        )
        with conn:
            yield conn

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.execute(SCHEMA)
