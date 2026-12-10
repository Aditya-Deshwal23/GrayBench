"""GrayBench console API: read-only GET endpoints, bound to 127.0.0.1 (D-045 (8); task C1), plus
exactly one state-changing operation, POST /v1/demo/runs (D-067 (4)): it starts one run of the one
allow-listed profile, the healthy functional check (``console/api/demo.py``).

Run from the repository root: ``uvicorn console.api.app:app --host 127.0.0.1 --port 8787``
(``make console-api``). Interactive docs at /docs (local only). Apart from that one operation,
nothing here writes a file, runs an experiment or a process; nothing calls faultd or reads Secrets,
ConfigMaps or the faultd token.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from console.api import audit as audit_view
from console.api import demo as demo_run
from console.api import demodata, experiments, overview, planned, recordviews, runs, stream
from console.api.core import Settings
from console.api.models import (
    Acceptance,
    Audit,
    CurrentRun,
    DemoFixture,
    DemoFixtureName,
    DemoPreflight,
    DemoRunList,
    DemoRunView,
    DemoStartRequest,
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


START_ACTION = "start-testbed-run"
LOCAL_ORIGIN = re.compile(r"http://(?:127\.0\.0\.1|localhost)(?::\d{1,5})?")


def require_console_request(request: Request) -> None:
    """The start request must be JSON, name its action in a header and come from this machine's
    console (Origin http://127.0.0.1 or http://localhost; a browser on another site cannot send
    the header without a CORS preflight, which this API refuses for POST)."""
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type != "application/json":
        raise HTTPException(status_code=415, detail="the start request must be application/json")
    if request.headers.get("x-graybench-action") != START_ACTION:
        raise HTTPException(
            status_code=403, detail=f"the start request needs X-GrayBench-Action: {START_ACTION}"
        )
    origin = request.headers.get("origin")
    if origin is not None and not LOCAL_ORIGIN.fullmatch(origin):
        raise HTTPException(
            status_code=403, detail="the start request must come from the console on this machine"
        )
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(status_code=403, detail="cross-site start requests are refused")


DemoFactory = Callable[[Repo, Callable[[], str]], demo_run.DemoManager]


def create_app(
    settings: Settings | None = None, demo_factory: DemoFactory | None = None
) -> FastAPI:
    """The app. ``demo_factory`` exists for tests (a fake probe and launcher); production uses the
    real host (``console.api.demo.SystemProbe``) and the fixed script."""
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
    factory: DemoFactory = demo_factory or demo_run.DemoManager
    app.state.demo = demo_manager = factory(repo, lambda: current_view.get().state)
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

    @app.get("/v1/demo/preflight", response_model=DemoPreflight, tags=["testbed run"])
    def get_demo_preflight() -> DemoPreflight:
        """The one allow-listed run profile (fixed by the server) and its live preflight checks
        (local files, pmset, kubectl get only); D-067 (4)."""
        return demo_manager.preflight()

    @app.post(
        "/v1/demo/runs",
        status_code=202,
        response_model=DemoRunView,
        tags=["testbed run"],
        responses={
            403: {"description": "missing action header, foreign origin or cross-site request"},
            409: {"description": "a console run is already running"},
            412: {"description": "preflight refused; the body carries the checks"},
            415: {"description": "the body is not application/json"},
        },
    )
    def start_demo_run(
        request: Request,
        body: DemoStartRequest,
        _guard: None = Depends(require_console_request),
    ) -> DemoRunView | JSONResponse:
        """Start one healthy functional check on the Mac development machine (D-067 (4)). The body
        is {profile, confirm: true} and nothing else; every run value is fixed by the server."""
        try:
            return demo_manager.start()
        except demo_run.DemoError as error:
            payload: dict[str, object] = {"detail": str(error), "request_id": _request_id(request)}
            if error.kind == "conflict":
                return JSONResponse(payload, status_code=409)
            if error.preflight is not None:
                payload["preflight"] = error.preflight.model_dump(mode="json")
            return JSONResponse(payload, status_code=412)

    @app.get("/v1/demo/runs", response_model=DemoRunList, tags=["testbed run"])
    def get_demo_runs() -> DemoRunList:
        """Console testbed runs on this machine, newest first (.graybench-data/console-demo/)."""
        return demo_manager.runs()

    @app.get("/v1/demo/runs/{run_id}", response_model=DemoRunView, tags=["testbed run"])
    def get_demo_run(run_id: str) -> DemoRunView:
        """One console run: status, steps, the script's checks, results, cleanup, log tail."""
        if not demo_manager.exists(run_id):
            raise HTTPException(status_code=404, detail=f"unknown console run {run_id!r}")
        return demo_manager.run_view(run_id)

    @app.get("/v1/demo-data/{name}", response_model=DemoFixture, tags=["records"])
    def get_demo_data(name: DemoFixtureName) -> DemoFixture:
        """A committed demo fixture (console/demo-data/v1), verbatim, with its SHA-256."""
        try:
            return demodata.fixture(repo, name)
        except demodata.FixtureMissing as missing:
            raise HTTPException(status_code=404, detail=f"missing fixture {missing}") from None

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
