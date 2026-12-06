"""GrayBench console API: read-only, GET only, bound to 127.0.0.1 (D-045 (8); task C1).

Run from the repository root: ``uvicorn console.api.app:app --host 127.0.0.1 --port 8787``
(``make console-api``). Interactive docs at /docs (local only). Nothing here writes a file, runs an
experiment, calls faultd or reads Secrets, ConfigMaps or the faultd token.
"""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from console.api import audit as audit_view
from console.api import experiments, overview, planned, recordviews, runs, stream
from console.api.core import Settings
from console.api.models import (
    Acceptance,
    Audit,
    CurrentRun,
    ExperimentDetail,
    ExperimentList,
    MilestoneChain,
    Overview,
    PickerState,
    Results,
    RootIndex,
    Seeds,
    Series,
    Share,
    Testbed,
    TestbedNoise,
)
from console.api.repo import Repo
from console.api.testbed import TestbedView

API_VERSION = "1.0.0"
DESCRIPTION = " ".join(
    (
        "Read-only console API of the GrayBench research testbed (ui-context.md §7 and",
        "Amendment 2026-12-06-UI-A1; D-045). Every response carries generated_at (API host wall",
        "clock) and sources[] (repo-relative path, SHA-256 or commit, evidence level,",
        "observed_at). Unknown values are null with a reason, never 0. Sources that do not",
        "exist yet answer with availability 'planned'. Evidence levels follow brief §F5;",
        "development-host runs are K8S-dev (D-042).",
    )
)


class RequestIdMiddleware:
    """Adds an X-Request-ID header to every response (ui-context §6 'error with request id')."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = [*message.get("headers", []), (b"x-request-id", request_id.encode())]
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_id)


def _request_id(request: Request) -> str | None:
    value = getattr(request.state, "request_id", None)
    return value if isinstance(value, str) else None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    repo = Repo(settings)
    app = FastAPI(
        title="GrayBench Console API",
        version=API_VERSION,
        description=DESCRIPTION,
        docs_url="/docs",
        redoc_url=None,
    )
    app.state.repo = repo
    app.state.hub = hub = stream.EventHub(settings.sse_buffer_size)
    app.state.watcher = watcher = stream.RunWatcher(repo)
    current_view = runs.CurrentRunView(repo)
    testbed_view = TestbedView(repo)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET"],
        allow_headers=["Last-Event-ID"],
        allow_credentials=False,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.add_middleware(RequestIdMiddleware)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        return JSONResponse(
            {"detail": error.detail, "request_id": _request_id(request)},
            status_code=error.status_code,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            {
                "detail": "invalid request parameters",
                "errors": str(error),
                "request_id": _request_id(request),
            },
            status_code=422,
        )

    @app.get("/", response_model=RootIndex, tags=["index"])
    def get_index() -> RootIndex:
        """What this server is: name, HEAD commit, links to /docs, /openapi.json, /v1/overview
        and the web console URLs."""
        return overview.root_index(repo, API_VERSION, DESCRIPTION)

    @app.get("/v1/overview", response_model=Overview, tags=["records"])
    def get_overview() -> Overview:
        """Repository state, milestones, gates G-A…G-B2, Gate A count, hosts, latest runs."""
        return overview.overview(repo)

    @app.get("/v1/experiments", response_model=ExperimentList, tags=["experiments"])
    def get_experiments() -> ExperimentList:
        """Runner-format experiments, the frozen simulator evidence and planned experiments."""
        return experiments.list_experiments(repo)

    @app.get(
        "/v1/experiments/{experiment_id}", response_model=ExperimentDetail, tags=["experiments"]
    )
    def get_experiment(experiment_id: str) -> ExperimentDetail:
        """Prereg (Markdown + SHA-256), FREEZE table re-checked now, plan grid, runs, deviations."""
        detail = experiments.experiment_detail(repo, experiment_id)
        if detail is None:
            raise HTTPException(status_code=404, detail=f"unknown experiment {experiment_id!r}")
        return detail

    @app.get(
        "/v1/experiments/{experiment_id}/results", response_model=Results, tags=["experiments"]
    )
    def get_results(experiment_id: str) -> Results:
        """Effects, regret and flags; sealed (no effects) while a pre-registered set is open."""
        results = experiments.experiment_results(repo, experiment_id)
        if results is None:
            raise HTTPException(status_code=404, detail=f"unknown experiment {experiment_id!r}")
        return results

    @app.get("/v1/acceptance", response_model=Acceptance, tags=["records"])
    def get_acceptance() -> Acceptance:
        """progress-tracker.md Appendix AT rows, verbatim."""
        return recordviews.acceptance(repo)

    @app.get("/v1/seeds", response_model=Seeds, tags=["records"])
    def get_seeds() -> Seeds:
        """Seed registry rows and usage notes; the next free block (never allocated)."""
        return recordviews.seeds(repo)

    @app.get("/v1/audit", response_model=Audit, tags=["records"])
    def get_audit(
        type_: str | None = Query(
            default=None, alias="type", description="comma-separated event types"
        ),
        since: str | None = Query(default=None, description="ISO 8601 date or date-time"),
        run: str | None = Query(default=None, description="run_id (run attempts and faults)"),
    ) -> Audit:
        """Decisions, Status log, run attempts, faults, freezes; picker event types planned."""
        try:
            return audit_view.audit(repo, type_, since, run)
        except audit_view.AuditQueryError as error:
            raise HTTPException(status_code=422, detail=str(error)) from None

    @app.get("/v1/milestones/{task_id}/chain", response_model=MilestoneChain, tags=["records"])
    def get_milestone_chain(task_id: str) -> MilestoneChain:
        """A tracker §2 task and its prerequisite chain with current statuses (D-029)."""
        chain = planned.milestone_chain(repo, task_id)
        if chain is None:
            raise HTTPException(status_code=404, detail=f"unknown tracker task {task_id!r}")
        return chain

    @app.get("/v1/picker/state", response_model=PickerState, tags=["planned"])
    def get_picker_state() -> PickerState:
        """Planned until M7.4: building milestone, prerequisite chain and the report §8 catalog."""
        return recordviews.picker_state(repo)

    @app.get("/v1/testbed/noise", response_model=TestbedNoise, tags=["testbed"])
    def get_testbed_noise() -> TestbedNoise:
        """Not measured (D-042; AT-R03 v2 first); AT-R03/AT-R04 rows and M2.3a SIM records."""
        return recordviews.testbed_noise(repo)

    @app.get("/v1/runs/current", response_model=CurrentRun, tags=["runs"])
    def get_current_run() -> CurrentRun:
        """The newest run.json with status running, else idle with the last run (TTL 1 s)."""
        return current_view.get()

    @app.get("/v1/runs/{run_id}/series", response_model=Series, tags=["runs"])
    def get_series(
        run_id: str,
        metric: Literal["p99", "p50"] = "p99",
        bin: Literal["1s", "5s", "10s"] = "1s",
    ) -> Series:
        """Per-class latency percentile per bin on the loadgen clock; scheduled fault windows."""
        try:
            return runs.series(repo, run_id, metric, runs.BIN_CHOICES[bin])
        except runs.RunNotFound:
            raise HTTPException(status_code=404, detail=f"unknown run {run_id!r}") from None

    @app.get("/v1/runs/{run_id}/share", response_model=Share, tags=["runs"])
    def get_share(run_id: str, window: Literal["1s", "5s", "10s"] = "5s") -> Share:
        """Pod × class request counts and fractions per window; fair share = 1 / n_pods."""
        try:
            return runs.share_view(repo, run_id, runs.BIN_CHOICES[window])
        except runs.RunNotFound:
            raise HTTPException(status_code=404, detail=f"unknown run {run_id!r}") from None

    @app.get("/v1/testbed", response_model=Testbed, tags=["testbed"])
    def get_testbed() -> Testbed:
        """Live kind topology (kubectl get only, TTL 5 s) plus versions, records, hosts, classes."""
        return testbed_view.get()

    @app.get(
        "/v1/stream/run",
        tags=["runs"],
        response_class=StreamingResponse,
        responses={
            200: {
                "description": (
                    "text/event-stream. Events: run_state (RunStateEvent), fault (FaultEvent), "
                    "heartbeat (HeartbeatEvent, every 2 s, no id). Ids are monotonic; send "
                    "Last-Event-ID to resume from the bounded buffer. Planned (D-045 (5)): bin, "
                    "share, picker_transition."
                ),
                "content": {"text/event-stream": {}},
            }
        },
    )
    async def stream_run(
        request: Request,
        last_event_id: str | None = Header(default=None),
        resume_from: str | None = Query(
            default=None,
            alias="last_event_id",
            description=(
                "Resume point for a client-initiated reconnect (EventSource cannot set headers); "
                "the Last-Event-ID header wins when both are sent."
            ),
        ),
    ) -> StreamingResponse:
        """Server-sent events for the run monitor (read-only)."""
        generator = stream.event_stream(
            hub,
            watcher,
            repo,
            stream.parse_last_event_id(last_event_id if last_event_id is not None else resume_from),
            request.is_disconnected,
        )
        return StreamingResponse(
            generator,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app


app = create_app()
