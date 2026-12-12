"""Web app: the HTTP API over the Run seam, an anonymous session per visitor, and the built frontend."""

from __future__ import annotations

import logging
import secrets
import sys
import threading
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sse_starlette import EventSourceResponse

from pricing_agent import knowledge, llm_pace, progress
from pricing_agent.checkpoint import CheckpointService, NoSuchAnswer, RunNotFinished
from pricing_agent.checkpoint import NotFound as RunNotFound
from pricing_agent.citations import saved_page_text
from pricing_agent.currency import Rates, UnknownCurrency
from pricing_agent.db import Database
from pricing_agent.fetching import LiveFetcher, Scrapfly, WaybackArchive
from pricing_agent.knowledge import KnowledgeBase
from pricing_agent.proposal import MAX_COMPETITORS
from pricing_agent.provider_config import search_chain
from pricing_agent.providers import (
    NLI,
    Archive,
    Fetcher,
    HttpNLI,
    LLMConfig,
    NoArchive,
    NoNLI,
    SavedArchive,
    SavedPageFetcher,
)
from pricing_agent.runs import (
    MAX_ANSWER_CHARS,
    InvalidAnswer,
    NotAwaitingAnswer,
    NotAwaitingConfirmation,
    NotFound,
    RunService,
    SearchExpansionInProgress,
    SearchExpansionUnavailable,
)
from pricing_agent.settings import Settings
from pricing_agent.visitor_limit import VisitorLimit

SESSION_COOKIE = "sid"
log = logging.getLogger(__name__)


class StartRun(BaseModel):
    product_description: str = Field(min_length=1, max_length=4000)
    # Empty: the main agent proposes competitors and the run waits for the founder to confirm them.
    competitor_url: str | None = Field(default=None, min_length=1, max_length=2000, pattern=r"^https?://")


class ConfirmedCompetitor(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    pricing_url: str = Field(min_length=1, max_length=2000, pattern=r"^https?://")


class ConfirmCompetitors(BaseModel):
    competitors: list[ConfirmedCompetitor] = Field(min_length=1, max_length=MAX_COMPETITORS)


class Answer(BaseModel):
    """The founder's answer to a direction question: an option, or typed text when `other` is true."""

    answer: str = Field(max_length=MAX_ANSWER_CHARS)
    other: bool = False


class CheckIn(BaseModel):
    # Empty: the founder pressed "I've reviewed this" without typing a decision.
    decision: str | None = Field(default=None, max_length=4000)


class CardAnswer(BaseModel):
    # The source the founder trusts; null leaves the card in doubt.
    source_id: int | None = None


class FollowUp(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    # The currency the founder reads unit prices in, as on the review; None: as the pages show them.
    currency: str | None = None


class _StderrHandler(logging.Handler):
    """Writes to whatever `sys.stderr` is when a line is logged (uvicorn's stream, or a test's capture)."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            sys.stderr.write(self.format(record) + "\n")
        except Exception:
            self.handleError(record)


def _print_our_log() -> None:
    """Print the `pricing_agent` loggers (such as each 429 wait in `llm_pace`) to stderr. Uvicorn sets up
    only its own loggers, and Hermes puts a handler on the root logger, which stops Python's fallback
    printer, so without this a run waiting out 429s prints nothing and looks stuck."""
    ours = logging.getLogger("pricing_agent")
    if not any(isinstance(h, _StderrHandler) for h in ours.handlers):
        handler = _StderrHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
        ours.addHandler(handler)
        ours.setLevel(logging.INFO)


def create_app(settings: Settings) -> FastAPI:
    _print_our_log()
    db = Database(settings.database_url)
    fetcher: Fetcher = (
        SavedPageFetcher(settings.fetch_fixture_dir)
        if settings.fetch_fixture_dir
        else LiveFetcher(
            scrapfly=Scrapfly(settings.scrapfly_api_key, settings.scrapfly_url)
            if settings.scrapfly_api_key
            else None
        )
    )
    # Archived copies, used only when the competitor's own page cannot be read.
    archive: Archive = (
        SavedArchive(settings.fetch_fixture_dir)
        if settings.fetch_fixture_dir
        else WaybackArchive(settings.wayback_url)
        if settings.wayback_url
        else NoArchive()
    )
    nli: NLI = HttpNLI(settings.nli_url, settings.nli_api_key) if settings.nli_url else NoNLI()
    llm = LLMConfig(settings.llm_base_url, settings.llm_api_key, settings.llm_model, settings.llm_name)
    llm_pace.configure(settings.llm_pace)
    runs = RunService(
        db,
        fetcher,
        llm,
        nli,
        hermes_home=str(settings.hermes_home),
        llm_fallbacks=settings.llm_fallbacks,
        limits=settings.run_limits,
        max_competitor_workers=settings.max_competitor_workers,
        archive=archive,
        search=search_chain(settings.tavily_api_key, settings.tavily_url, keyless=settings.keyless_search),
    )
    checkpoints = CheckpointService(
        db,
        runs,
        llm,
        hermes_home=str(settings.hermes_home),
        llm_fallbacks=settings.llm_fallbacks,
        rates=Rates(db, settings.rates_url),
    )
    kb = KnowledgeBase(db)
    # Without a set secret, address hashes last only until the next restart; the per-visitor count stays.
    secret = (
        settings.visitor_hash_secret.encode() if settings.visitor_hash_secret else secrets.token_bytes(32)
    )
    visitor_limit = VisitorLimit(db, settings.runs_per_visitor_per_day, secret)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        db.init_schema()
        knowledge.init_schema(db)
        visitor_limit.init_schema()
        if settings.knowledge_seed:
            knowledge.rebuild(db, knowledge.load_seed(settings.knowledge_seed))
        else:
            log.warning("No knowledge base seed file: the knowledge base keeps whatever it held before.")
        knowledge.serve_to_agents(kb)
        checkpoints.init_schema()
        runs.fail_interrupted_runs()
        yield

    app = FastAPI(title="Pricing Evidence", lifespan=lifespan)

    @app.middleware("http")
    async def session(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        sid = request.cookies.get(SESSION_COOKIE)
        is_new = not sid
        request.state.session_id = sid or secrets.token_urlsafe(24)
        response = await call_next(request)
        if is_new:
            response.set_cookie(
                SESSION_COOKIE,
                request.state.session_id,
                httponly=True,
                samesite="lax",
                secure=settings.secure_cookies,
                max_age=60 * 60 * 24 * 60,
            )
        return response

    @app.post("/api/runs", status_code=201)
    def start_run(body: StartRun, request: Request) -> dict[str, str]:
        # Behind the host's proxy, uvicorn's --proxy-headers puts the visitor's address in request.client.
        taken = visitor_limit.take(request.state.session_id, request.client.host if request.client else None)
        if taken.refusal:
            raise HTTPException(status_code=429, detail=taken.refusal)
        try:
            run_id = runs.start(
                session_id=request.state.session_id,
                product_description=body.product_description,
                competitor_url=body.competitor_url,
            )
        except BaseException:
            visitor_limit.refund(taken)
            raise
        # A hosted NLI service sleeps when idle: start it while the run proposes competitors.
        threading.Thread(target=nli.wake, daemon=True).start()
        return {"id": run_id}

    @app.get("/api/runs")
    def list_runs(request: Request) -> dict:
        return {"runs": runs.history(session_id=request.state.session_id)}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str, request: Request) -> dict:
        run = runs.get(session_id=request.state.session_id, run_id=run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found.")
        return run

    @app.post("/api/runs/{run_id}/competitors")
    def confirm_competitors(run_id: str, body: ConfirmCompetitors, request: Request) -> dict:
        """The founder confirms the competitor list, as proposed or edited; the price search starts."""
        sid = request.state.session_id
        try:
            runs.confirm(
                session_id=sid, run_id=run_id, competitors=[c.model_dump() for c in body.competitors]
            )
        except NotFound:
            raise HTTPException(status_code=404, detail="Run not found.") from None
        except NotAwaitingConfirmation:
            raise HTTPException(
                status_code=409, detail="The run is not waiting for its competitors."
            ) from None
        except SearchExpansionInProgress:
            raise HTTPException(
                status_code=409, detail="Wait for the additional candidate search to finish."
            ) from None
        return runs.get(session_id=sid, run_id=run_id) or {}

    @app.post("/api/runs/{run_id}/competitors/search")
    def search_more_competitors(run_id: str, request: Request) -> dict:
        """Run one additional web-and-model discovery pass before the founder confirms competitors."""
        sid = request.state.session_id
        try:
            runs.expand_competitors(session_id=sid, run_id=run_id)
        except NotFound:
            raise HTTPException(status_code=404, detail="Run not found.") from None
        except SearchExpansionUnavailable:
            raise HTTPException(
                status_code=409, detail="Additional candidates were already searched, or the run moved on."
            ) from None
        return runs.get(session_id=sid, run_id=run_id) or {}

    @app.post("/api/runs/{run_id}/questions/{question_id}/answer")
    def answer_question(run_id: str, question_id: int, body: Answer, request: Request) -> dict:
        """The founder answers a direction question an agent waits on; the run goes on."""
        sid = request.state.session_id
        try:
            runs.answer_question(
                session_id=sid, run_id=run_id, question_id=question_id, answer=body.answer, other=body.other
            )
        except NotFound:
            raise HTTPException(status_code=404, detail="Question not found.") from None
        except NotAwaitingAnswer:
            raise HTTPException(
                status_code=409, detail="The question is not waiting for an answer."
            ) from None
        except InvalidAnswer:
            raise HTTPException(
                status_code=422, detail="Pick one of the options, or type your own answer."
            ) from None
        return runs.get(session_id=sid, run_id=run_id) or {}

    @app.get("/api/runs/{run_id}/progress")
    def stream_progress(
        run_id: str, request: Request, last_event_id: Annotated[str | None, Header()] = None
    ) -> EventSourceResponse:
        """What the two agents do with each claim, over SSE. A new connection (a page reload) first gets the
        progress so far from Postgres; a reconnecting EventSource resumes after its Last-Event-ID."""
        if progress.run_status(db, session_id=request.state.session_id, run_id=run_id) is None:
            raise HTTPException(status_code=404, detail="Run not found.")
        after = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0
        return EventSourceResponse(
            progress.stream(db, request.state.session_id, run_id, after),
            ping=progress.KEEPALIVE_SECONDS,
            # Tell proxies (nginx and others) not to buffer the stream.
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/companies")
    def list_companies(q: str = "", tag: Annotated[list[str] | None, Query()] = None) -> dict:
        """The company directory. `tag` is `kind:value`, such as `customer:SMB`; a company needs all."""
        return {"companies": kb.search(q, knowledge.parse_tags(tag or [])), "tags": kb.all_tags()}

    @app.get("/api/runs/{run_id}/sources/{source_id}/page")
    def get_saved_page(run_id: str, source_id: int, request: Request) -> dict[str, str]:
        text = saved_page_text(db, session_id=request.state.session_id, run_id=run_id, source_id=source_id)
        if text is None:
            raise HTTPException(status_code=404, detail="Saved page not found.")
        return {"text": text}

    def _after_run(call: Callable[[], dict]) -> dict:
        try:
            return call()
        except RunNotFound:
            raise HTTPException(status_code=404, detail="Run not found.") from None
        except RunNotFinished:
            raise HTTPException(status_code=409, detail="The run has not finished yet.") from None

    @app.get("/api/runs/{run_id}/review")
    def get_review(run_id: str, request: Request, currency: str | None = None) -> dict:
        sid = request.state.session_id
        try:
            return _after_run(
                lambda: checkpoints.review(session_id=sid, run_id=run_id, currency=currency or None)
            )
        except UnknownCurrency:
            raise HTTPException(status_code=400, detail="No exchange rate for that currency.") from None

    @app.post("/api/runs/{run_id}/checkpoint", status_code=201)
    def check_in(run_id: str, body: CheckIn, request: Request) -> dict:
        sid = request.state.session_id
        return _after_run(lambda: checkpoints.check_in(session_id=sid, run_id=run_id, decision=body.decision))

    @app.post("/api/runs/{run_id}/cards/{card_id}/answer")
    def answer_card(run_id: str, card_id: str, body: CardAnswer, request: Request) -> dict:
        sid = request.state.session_id
        try:
            return _after_run(
                lambda: checkpoints.answer_card(
                    session_id=sid, run_id=run_id, card_id=card_id, source_id=body.source_id
                )
            )
        except NoSuchAnswer:
            raise HTTPException(status_code=404, detail="No such review card or source.") from None

    @app.post("/api/runs/{run_id}/followups", status_code=201)
    def ask(run_id: str, body: FollowUp, request: Request) -> dict:
        sid = request.state.session_id
        # Another visitor's run is refused as not found by `ask` below, never by the limit.
        if progress.run_status(db, session_id=sid, run_id=run_id) is not None and (
            refusal := visitor_limit.followup_refusal(run_id)
        ):
            raise HTTPException(status_code=429, detail=refusal)
        try:
            return _after_run(
                lambda: checkpoints.ask(
                    session_id=sid, run_id=run_id, message=body.message, currency=body.currency or None
                )
            )
        except UnknownCurrency:
            raise HTTPException(status_code=400, detail="No exchange rate for that currency.") from None

    if settings.web_dist:
        app.mount("/", StaticFiles(directory=settings.web_dist, html=True), name="web")

    return app
