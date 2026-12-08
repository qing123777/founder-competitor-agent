"""Live progress (ticket #13): what the two agents do with each claim, in plain words, for the founder.
While the main agent proposes competitors (#32), each of its tool calls is a run-level step with no claim; so
are its steps while it searches and checks (#41), which also say which competitor they belong to.

Each step is written to Postgres in the same transaction as the claim change it describes, so a page reload
reads the same progress back (ADR 0005). The app streams the rows to the browser over SSE. No raw logs: a
caption is one short sentence a founder understands.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
import uuid
from collections.abc import AsyncIterator
from typing import Any, Literal
from urllib.parse import urlsplit

from sse_starlette import ServerSentEvent
from starlette.concurrency import run_in_threadpool

from pricing_agent import includes, usage
from pricing_agent.db import Database
from pricing_agent.labels import OFFICIAL_PAGE

log = logging.getLogger(__name__)

Step = Literal["found", "handed", "checking", "sentback", "labelled"]
ToolStep = Literal["tool_start", "tool_done", "tool_failed"]  # and "competitor_done", with no tool call

# Which agent holds the claim after each step; a labelled claim is done.
AGENT_OF: dict[str, str | None] = {
    "found": "main",
    "handed": "evaluator",
    "checking": "evaluator",
    "sentback": "main",
    "labelled": None,
    "tool_start": "main",
    "tool_done": "main",
    "tool_failed": "main",
    "competitor_done": "main",
}

HANDED = "Handed to the evaluator agent"
CHECKING = "Checking the quote on the saved page…"

# Proxies buffer or drop a silent stream, so the stream sends a comment at least this often.
KEEPALIVE_SECONDS = 15


def _lock_run(conn: Any, run_id: str) -> None:
    # Both agents write events at once. An id is given at insert but seen at commit, so without this lock a
    # later id could commit first and the stream, which reads past the last id it sent, would skip the earlier
    # one. The lock lasts until the transaction commits, so a run's events commit in id order.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 13))", (run_id,))


def add(conn: Any, run_id: str, claim_id: int, step: Step, caption: str, label: str | None = None) -> None:
    _lock_run(conn, run_id)
    # The competitor whose search recorded the claim: the same key as its steps (#41).
    conn.execute(
        "INSERT INTO progress_events (run_id, claim_id, step, caption, label, competitor) "
        "VALUES (%s, %s, %s, %s, %s, (SELECT COALESCE(competitor, company) FROM claims WHERE id = %s))",
        (run_id, claim_id, step, caption, label, claim_id),
    )


def found(conn: Any, run_id: str, claim_id: int, claim: dict[str, Any]) -> None:
    """The main agent recorded a claim."""
    value = str(claim.get("value_text", ""))
    kind = claim.get("kind")
    if kind == "price":
        caption = f"Found a price: {value}"
    elif kind == "included":
        plan = claim.get("plan") or "a plan"
        match claim.get("inclusion"):
            case includes.FREE_QUOTA:
                caption = f"Found the free quota of {plan}: {value}"
            case includes.FEATURE:
                caption = f"Found a key feature of {plan}: {value}"
            case _:
                caption = f"Found what {plan} includes: {value}"
    else:
        caption = f"Found a fact: {value}"
    add(conn, run_id, claim_id, "found", caption)


def handed(conn: Any, run_id: str, claim_id: int) -> None:
    add(conn, run_id, claim_id, "handed", HANDED)


def checking(conn: Any, run_id: str, claim_id: int) -> None:
    add(conn, run_id, claim_id, "checking", CHECKING)


def sent_back(conn: Any, run_id: str, claim_id: int, reason: str) -> None:
    """The evaluator agent returns a claim to the main agent, saying why (the rules come with ticket #6)."""
    add(conn, run_id, claim_id, "sentback", f"Sent back: {reason}")


def labelled(conn: Any, run_id: str, claim_id: int, label: str, reason: str | None) -> None:
    name = label[0].upper() + label[1:]
    caption = name if not reason or reason == OFFICIAL_PAGE else f"{name}: {reason}"
    add(conn, run_id, claim_id, "labelled", caption, label)


# ---- the main agent's steps while it proposes competitors (#32), searches and checks (#41) ----

RANKING_CAPTION = "Ranking competitors by the tags they share with you"
RECORDING_CAPTION = "Recording a fact"
ASKING_CAPTION = "Asking you a question"
HANDING_CAPTION = "Handing facts to the evaluator agent"
CHECKING_CAPTION = "Checking a fact against its saved page"
RELAYING_CAPTION = "Passing on a question for you"
DONE_CAPTION = "Done"
OTHER_CAPTION = "Taking another step"
CAPTION_CHARS = 80

# A word that looks like a credential: a known key prefix, a key=value pair, or a long run of letters and
# digits. Shown as an ellipsis, so a key the model pasted into a search never reaches the page.
_KEY = re.compile(
    r"^(?:sk-|gsk_|tvly-|pk_|rk_|hf_|ghp_|xox|AIza|Bearer)|(?:key|token|secret|password)\w*[=:]"
    r"|^(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[\w-]{24,}$",
    re.IGNORECASE,
)


def _plain_word(word: str) -> str:
    """A web address as its host and path, with no scheme, query string or fragment; a key, or any part of
    an address that looks like one, as an ellipsis."""
    if word.lower().startswith(("http://", "https://")):
        parts = urlsplit(word)
        word = ((parts.hostname or "") + parts.path).rstrip("/")
    else:
        address = re.split(r"[?#]", word, maxsplit=1)[0]
        if address != word and "." in address:
            word = address
    word = word.removeprefix("www.")
    return "/".join("…" if _KEY.search(part) else part for part in word.split("/")) or "…"


def _plain(text: str) -> str:
    words: list[str] = []
    for word in str(text).split():
        plain = _plain_word(word)
        if not (plain == "…" and words and words[-1] == "…"):
            words.append(plain)
    line = " ".join(words)
    return line if len(line) <= CAPTION_CHARS else line[: CAPTION_CHARS - 1].rstrip() + "…"


def tool_caption(name: str, args: dict[str, Any]) -> str:
    """What a tool call does in plain words, from a fixed table (no model call): never a tool name or JSON."""
    match name:
        case "search_knowledge_base":
            tags = args.get("tags")
            tags = tags if isinstance(tags, list) else []
            words = _plain(args.get("query") or ", ".join(str(t).split(":")[-1] for t in tags))
            return f"Searching the company directory: {words}" if words else "Searching the company directory"
        case "search_web":
            words = _plain(args.get("query") or "")
            return f"Searching the web: {words}" if words else "Searching the web"
        case "read_page":
            return opening_caption(str(args.get("url") or ""))
        case "propose_competitors":
            return RANKING_CAPTION
        case "record_claim":
            return RECORDING_CAPTION
        case "ask_founder":
            return ASKING_CAPTION
        case "delegate_task":
            return HANDING_CAPTION
        case "check_support":
            return CHECKING_CAPTION
        case "relay_question":
            return RELAYING_CAPTION
        case _:
            return OTHER_CAPTION


def opening_caption(url: str) -> str:
    """Fetching and saving a page."""
    return f"Opening {_plain(url)}".rstrip()


def reading_caption(url: str) -> str:
    """The main agent reading a saved page: its whole conversation on the page, tool calls included."""
    return f"Reading {_plain(url)}".rstrip()


def _failed(result: Any) -> bool:
    """Whether a tool's result is an error: our tools answer `{"error": ...}`, as JSON text or a dict."""
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except ValueError:
            return False
    return isinstance(result, dict) and "error" in result


class _Numbers:
    """The run's tool call numbers, shared by the proposal's and each competitor's steps."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.last: int | None = None  # read from the run's steps so far at the first step


class ToolSteps:
    """Turns the main agent's tool calls into run-level progress: `started` and `done` take the arguments of
    Hermes' `tool_start_callback` and `tool_complete_callback`. Calls are numbered as they start, after the
    run's earlier steps, and a number is never used twice in a run: when the earlier steps cannot be read, the
    step is not shown rather than given a number that may be taken (under parallel calls, their events may be
    stored in a slightly different order). A call whose result is our tools' `{"error": ...}` ends as
    `tool_failed`: Hermes calls the complete callback on an error too. A finished call is matched to the
    earliest open call with the same id and tool (some models reuse ids). `competitor` names the competitor
    every step belongs to (None while proposing); `for_competitor` gives one that shares the numbering.

    `step` is a step the run's code takes itself, such as opening a pricing page, with a caption of its own
    and named `tool` in the run's usage (#43): use it as a context manager; it ends as failed when the code
    inside says so (`failed()`) or raises.
    `begin` and `end` are the same for any key the caller picks."""

    def __init__(
        self, db: Database, run_id: str, competitor: str | None = None, numbers: _Numbers | None = None
    ) -> None:
        self.db = db
        self.run_id = run_id
        self.competitor = competitor
        self._numbers = numbers or _Numbers()
        self._lock = threading.Lock()
        self._open: dict[tuple[str | None, str], list[tuple[int, str]]] = {}

    def for_competitor(self, name: str) -> ToolSteps:
        return ToolSteps(self.db, self.run_id, name, self._numbers)

    def started(self, call_id: str | None, name: str, args: dict[str, Any] | None, /) -> None:
        self.begin((call_id, name), tool_caption(name, args or {}))

    def done(self, call_id: str | None, name: str, args: dict[str, Any] | None, result: Any, /) -> None:
        self.end((call_id, name), _failed(result))

    def begin(self, key: tuple[str | None, str], caption: str) -> None:
        number = self._next_number()
        if number is None:
            return  # the step is not shown: its end then finds no open call either
        with self._lock:
            self._open.setdefault(key, []).append((number, caption))
        self._write(number, "tool_start", caption)

    def end(self, key: tuple[str | None, str], failed: bool) -> None:
        with self._lock:
            calls = self._open.get(key)
            if not calls:
                return
            number, caption = calls.pop(0)
        self._write(number, "tool_failed" if failed else "tool_done", caption)

    def step(self, caption: str, tool: str) -> CodeStep:
        return CodeStep(self, caption, tool)

    def competitor_done(self, caption: str) -> None:
        """This competitor's search has ended: `caption` says how ("Done", or why it was not checked)."""
        if self.competitor is None:
            return
        try:
            with self.db.connect() as conn:
                _lock_run(conn, self.run_id)
                conn.execute(
                    "INSERT INTO progress_events (run_id, step, caption, competitor) "
                    "VALUES (%s, 'competitor_done', %s, %s)",
                    (self.run_id, caption, self.competitor),
                )
        except Exception:
            log.exception("run %s: could not store the end of a competitor's search", self.run_id)

    def _next_number(self) -> int | None:
        with self._numbers.lock:
            if self._numbers.last is None:
                try:
                    with self.db.connect() as conn:
                        row = conn.execute(
                            "SELECT COALESCE(max(tool_call), 0) AS n FROM progress_events WHERE run_id = %s",
                            (self.run_id,),
                        ).fetchone()
                except Exception:
                    log.exception("run %s: could not read the progress steps so far", self.run_id)
                    return None
                self._numbers.last = int(row["n"]) if row else 0
            self._numbers.last += 1
            return self._numbers.last

    def _write(self, number: int, step: ToolStep, caption: str) -> None:
        # Hermes drops a callback's error into its debug log, so it is logged here.
        try:
            with self.db.connect() as conn:
                _lock_run(conn, self.run_id)
                conn.execute(
                    "INSERT INTO progress_events (run_id, tool_call, step, caption, competitor) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (self.run_id, number, step, caption, self.competitor),
                )
        except Exception:
            log.exception("run %s: could not store a progress step", self.run_id)


class CodeStep:
    """One step the run's code takes itself (see `ToolSteps.step`)."""

    def __init__(self, steps: ToolSteps, caption: str, tool: str) -> None:
        self.steps = steps
        self.caption = caption
        self.tool = tool  # its name in the run's usage (#43)
        self._key = (f"code-{id(self)}", "")
        self._failed = False

    def failed(self) -> None:
        self._failed = True

    def __enter__(self) -> CodeStep:
        usage.count_tool(self.tool)
        self.steps.begin(self._key, self.caption)
        return self

    def __exit__(self, kind: object, *_: object) -> None:
        self.steps.end(self._key, self._failed or kind is not None)


def run_status(db: Database, *, session_id: str, run_id: str) -> str | None:
    """The run's status, or None when it is not this visitor's run."""
    try:
        uuid.UUID(run_id)
    except ValueError:
        return None
    with db.connect() as conn:
        row = conn.execute(
            "SELECT status FROM runs WHERE id = %s AND session_id = %s", (run_id, session_id)
        ).fetchone()
    return row["status"] if row else None


def events_after(db: Database, run_id: str, after: int) -> list[dict[str, Any]]:
    """The run's progress events after event `after` (0: all), oldest first, as sent to the browser."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, claim_id, tool_call, step, caption, label, competitor, at FROM progress_events "
            "WHERE run_id = %s AND id > %s ORDER BY id",
            (run_id, after),
        ).fetchall()
    return [
        {
            "id": r["id"],
            # None for a run-level step, which has `tool_call` instead: the n-th tool call of the proposal.
            "claim_id": None if r["claim_id"] is None else f"c{r['claim_id']}",
            "tool_call": r["tool_call"],
            "step": r["step"],
            "agent": AGENT_OF[r["step"]],
            "caption": r["caption"],
            "label": r["label"],
            # The competitor a step or claim belongs to (#41); None on the proposal's steps.
            "competitor": r["competitor"],
            "at": r["at"].isoformat(),
        }
        for r in rows
    ]


POLL_SECONDS = 0.3
LIVE = frozenset({"proposing", "running"})  # run statuses whose stream stays open


async def stream(db: Database, session_id: str, run_id: str, after: int) -> AsyncIterator[ServerSentEvent]:
    """The run's progress after event `after`, then new events as they are written, until the run ends; then
    one `end` event with the run's status. Each event's id lets a reconnecting EventSource resume."""
    while True:
        # Status first: events written before the run ended are then all read below.
        status = await run_in_threadpool(lambda: run_status(db, session_id=session_id, run_id=run_id))
        for event in await run_in_threadpool(events_after, db, run_id, after):
            after = event["id"]
            yield ServerSentEvent(json.dumps(event, ensure_ascii=False), event="progress", id=str(after))
        # A run still proposing competitors keeps the stream open; one waiting for the founder ends it, and
        # the page opens a new stream once the founder confirms (ticket #11).
        if status not in LIVE:
            yield ServerSentEvent(json.dumps({"status": status}), event="end")
            return
        await asyncio.sleep(POLL_SECONDS)
