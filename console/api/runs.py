"""GET /v1/runs/{run_id}/series, /v1/runs/{run_id}/share and /v1/runs/current.

Raw files are verified against the experiment's tracked ``raw/manifest.json`` (bytes and SHA-256)
before they are read; a missing or different file answers "unavailable" with the reason. Clocks
are never mixed: bins use the loadgen clock only; fault alignment stays on the runner monotonic
clock; faultd log times stay pod-clock and opaque (D-038; P-M2.2 carried item (a)).
"""

from __future__ import annotations

import gzip
import json
import socket
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, cast

from graybench_runner import classes as runner_classes
from pydantic import JsonValue

from console.api import gitinfo
from console.api.core import TTLCache, evidence_info, wall_now
from console.api.derive import (
    METHOD,
    SHARE_METHOD,
    UNKNOWN_POD,
    Quantiles,
    Req,
    ShareRow,
    bins,
    deviates,
    parse_records,
    quantiles,
    scheduled_faults,
    share,
)
from console.api.experiments import (
    RUN_ID,
    Runner,
    as_dict,
    as_float,
    as_int,
    as_list,
    as_str,
    host_label,
    load_runner,
    raw_check,
    runner_ids,
    runner_wall,
)
from console.api.models import (
    ClassQuantiles,
    ClassSeries,
    CurrentRun,
    FaultAlignment,
    FaultdEvent,
    FaultsInfo,
    LineRef,
    MonoReading,
    Phase,
    RawCheck,
    RunMeta,
    ScheduledFault,
    Series,
    SeriesPoint,
    Share,
    ShareCell,
    ShareClass,
    ShareWindow,
)
from console.api.repo import Repo, SourceLog

BIN_CHOICES = {"1s": 1, "5s": 5, "10s": 10}
CLOCK_NOTE = " ".join(
    (
        "loadgen_mono_us only: t = (t_send_us − t0_us) / 1e6 s, t0_us from",
        "loadgen_summary.json of the same run (D-038)",
    )
)
SCHEDULE_NOTE = " ".join(
    (
        "scheduled, in scenario seconds from the experiment spec; the loadgen-clock onset is",
        "later than scheduled by an unmeasured delay d ≥ 0 (run.json t0_note; P-M2.2 carried",
        "item (a))",
    )
)
FAULT_CLOCK_NOTE = " ".join(
    (
        "Scheduled windows: scenario seconds. Alignment: runner monotonic clock (scheduled vs",
        "faultd 2xx acknowledgement, as run.json records it). faultd log: pod clock and pod",
        "wall time, passed through as opaque values. No value is converted or subtracted",
        "across clocks.",
    )
)
ELAPSED_NOTE = "display only, not a measurement (runner wall start vs API host wall clock)"


class RunNotFound(LookupError):
    """No experiment knows this run id."""


@dataclass(frozen=True)
class Located:
    runner: Runner
    run: dict[str, object]
    run_rel: str
    scenario: str | None
    arm: str | None
    seed: int | None
    status: str | None


def locate(repo: Repo, log: SourceLog, run_id: str) -> Located:
    """The experiment and run.json of ``run_id`` (state.jsonl, the manifest or the raw folder)."""
    if not RUN_ID.match(run_id) or run_id.startswith("idle-"):
        raise RunNotFound(run_id)
    for exp_id in runner_ids(repo):
        folder = f"experiments/{exp_id}"
        manifest = repo.json(f"{folder}/raw/manifest.json")
        listed = manifest is not None and any(
            key.startswith(f"raw/{run_id}/") for key in as_dict(manifest[0])
        )
        run_rel = f"{folder}/raw/{run_id}/run.json"
        if not listed and not repo.files.exists(run_rel):
            continue
        runner = load_runner(repo, log, exp_id)
        run = runner.runs.get(run_id)
        if run is None:
            loaded = repo.json(run_rel)
            run = as_dict(loaded[0]) if loaded else {}
            if loaded:
                log.file(loaded[1], "K8S-dev")
        row = next((r for r in reversed(runner.state or []) if r.run_id == run_id), None)
        return Located(
            runner=runner,
            run=run,
            run_rel=run_rel,
            scenario=as_str(run.get("scenario")) or (row.scenario if row else None),
            arm=as_str(run.get("arm")) or (row.arm if row else None),
            seed=as_int(run.get("seed"))
            if as_int(run.get("seed")) is not None
            else (row.seed if row else None),
            status=as_str(run.get("status")) or (row.status if row else None),
        )
    raise RunNotFound(run_id)


def run_meta(loc: Located) -> RunMeta:
    run = loc.run
    dirty = run.get("dirty")
    return RunMeta(
        experiment_id=loc.runner.id,
        run_id=as_str(run.get("run_id")) or loc.run_rel.split("/")[-2],
        scenario=loc.scenario,
        arm=loc.arm,
        seed=loc.seed,
        status=loc.status,
        evidence=evidence_info("K8S-dev"),
        start=runner_wall(run.get("start")),
        end=runner_wall(run.get("end")),
        git_commit=as_str(run.get("git_commit")),
        dirty=dirty if isinstance(dirty, bool) else None,
        host_label=host_label(run) if run else None,
    )


def _phase(value: object) -> Phase | None:
    item = as_dict(value)
    start, end = as_float(item.get("start_s")), as_float(item.get("end_s"))
    if start is None or end is None:
        return None
    return Phase(
        start_s=start,
        end_s=end,
        target_rate_per_s=as_float(item.get("target_rate_per_s")),
        scheduled=as_int(item.get("scheduled")),
        sent=as_int(item.get("sent")),
        achieved_rate_per_s=as_float(item.get("achieved_rate_per_s")),
    )


@dataclass(frozen=True)
class LoadgenData:
    t0_us: int | None
    phases: list[Phase]
    measured: Phase | None
    records: list[Req]
    bad_records: int
    checks: list[RawCheck]
    reason: str | None


def _decode_records(data: bytes) -> tuple[list[Req], int]:
    rows: list[dict[str, object]] = []
    bad = 0
    for line in gzip.decompress(data).decode("utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(as_dict(json.loads(line)))
        except json.JSONDecodeError:
            bad += 1
    records, invalid = parse_records(rows)
    return records, bad + invalid


def loadgen_data(repo: Repo, log: SourceLog, loc: Located) -> LoadgenData:
    run_id = loc.run_rel.split("/")[-2]
    req_check = raw_check(repo, loc.runner, run_id, "requests.jsonl.gz")
    sum_check = raw_check(repo, loc.runner, run_id, "loadgen_summary.json")
    checks = [req_check, sum_check]
    failed = [c.reason for c in checks if not c.matches and c.reason]
    if failed:
        return LoadgenData(None, [], None, [], 0, checks, "; ".join(failed))
    summary = repo.json(sum_check.path)
    data = as_dict(summary[0]) if summary else {}
    if summary:
        log.file(summary[1], "K8S-dev", "loadgen_summary.json (t0_us, phases)")
    decoded = repo.files.parsed(req_check.path, "records", lambda s: _decode_records(s.data))
    snap = repo.files.snapshot(req_check.path)
    if decoded is None or snap is None:
        return LoadgenData(None, [], None, [], 0, checks, f"{req_check.path} is not readable")
    log.file(snap, "K8S-dev", "loadgen request records (manifest SHA-256 verified)")
    phases = [p for p in (_phase(x) for x in as_list(data.get("phases"))) if p is not None]
    t0 = as_int(data.get("t0_us"))
    reason = None if t0 is not None else "loadgen_summary.json has no t0_us"
    return LoadgenData(
        t0, phases, _phase(data.get("measured_window")), decoded[0], decoded[1], checks, reason
    )


def class_order(repo: Repo, log: SourceLog, loc: Located) -> tuple[list[str], dict[str, int]]:
    """Class names in deploy/classes.yaml order with their SLOs (ms)."""
    rel = as_str((loc.runner.spec or {}).get("classes")) or "deploy/classes.yaml"
    snap = repo.files.snapshot(rel)
    if snap is None:
        return [], {}
    schema = repo.files.path("deploy/classes.schema.json")
    try:
        table = runner_classes.parse(
            snap.data, schema if schema.is_file() else runner_classes.DEFAULT_SCHEMA_PATH
        )
    except runner_classes.ClassTableError:
        return [], {}
    log.file(snap, "SRC", f"class table {table.hash[:12]}…")
    return [c.name for c in table.classes], {c.name: c.slo_ms for c in table.classes}


def _mono(value: object) -> MonoReading | None:
    item = as_dict(value)
    number = as_float(item.get("value"))
    return (
        MonoReading(value=number, clock="runner_mono")
        if number is not None and item.get("clock") == "runner_mono"
        else None
    )


def faults_info(repo: Repo, log: SourceLog, loc: Located) -> FaultsInfo:
    r = loc.runner
    scenario = as_dict(as_dict((r.spec or {}).get("scenarios")).get(loc.scenario or ""))
    windows = scheduled_faults(scenario)
    scheduled = [
        ScheduledFault(
            fault=w.fault,
            label="scheduled",
            pod_index=w.pod_index,
            pod_index_seed=w.pod_index_seed,
            start_s=w.start_s,
            duration_s=w.duration_s,
            lead_s=w.lead_s,
            lag_s=w.lag_s,
            window_start_s=w.window_start_s,
            window_end_s=w.window_end_s,
            ramp_ms=w.ramp_ms,
            params_ref=w.params_ref,
            note=SCHEDULE_NOTE,
        )
        for w in windows
    ]
    spec_state: Literal["equal", "different", "unknown"] = "unknown"
    spec_reason: str | None = "experiment.yaml or run.json git_commit unavailable"
    commit = as_str(loc.run.get("git_commit"))
    spec_snap = repo.files.snapshot(r.spec_rel) if r.spec_rel else None
    if commit and spec_snap and r.spec_rel:
        at_commit = gitinfo.show_file(
            repo.settings.root, commit, r.spec_rel, repo.settings.git_timeout_s
        )
        if at_commit is None:
            spec_reason = f"git show {commit[:7]}:{r.spec_rel} failed"
        else:
            spec_state = "equal" if at_commit == spec_snap.data else "different"
            dirty = loc.run.get("dirty")
            spec_reason = (
                f"compared with git show {commit[:7]}:{r.spec_rel}; run.json dirty={dirty}"
                if dirty is not False
                else None
            )
    alignment = [
        FaultAlignment(
            fault=as_str(item.get("fault")),
            scheduled_start=_mono(item.get("scheduled_start")),
            ack_start=_mono(item.get("ack_start")),
            scheduled_stop=_mono(item.get("scheduled_stop")),
            ack_stop=_mono(item.get("ack_stop")),
            start_alignment_error_ms=as_float(item.get("start_alignment_error_ms")),
            stop_alignment_error_ms=as_float(item.get("stop_alignment_error_ms")),
            actual_start_wall=runner_wall(item.get("actual_start_wall")),
            actual_stop_wall=runner_wall(item.get("actual_stop_wall")),
            lead_s=as_float(item.get("lead_s")),
            lag_s=as_float(item.get("lag_s")),
        )
        for item in (as_dict(x) for x in as_list(loc.run.get("fault_alignment")))
    ]
    events: list[FaultdEvent] = []
    run_id = loc.run_rel.split("/")[-2]
    for key in sorted(as_dict(r.manifest)):
        prefix = f"raw/{run_id}/faults-"
        if not key.startswith(prefix) or not key.endswith(".jsonl"):
            continue
        check = raw_check(repo, r, run_id, key.split("/")[-1])
        if not check.matches:
            continue
        loaded = repo.text(check.path)
        if loaded is None:
            continue
        text, snap = loaded
        log.file(snap, "K8S-dev", "faultd log (pod clock, opaque)")
        pod_uid = key[len(prefix) : -len(".jsonl")]
        for number, line in enumerate(text.splitlines(), start=1):
            try:
                item = as_dict(json.loads(line))
            except json.JSONDecodeError:
                continue
            events.append(
                FaultdEvent(
                    pod_uid=pod_uid,
                    fault=as_str(item.get("fault")),
                    phase=as_str(item.get("phase")),
                    params=cast(JsonValue, item.get("params")),
                    effective=cast(JsonValue, item.get("effective")),
                    t_pod_us_opaque=as_int(item.get("t_pod_us")),
                    wall_opaque=as_str(item.get("wall")),
                    source=LineRef(path=check.path, line=number),
                )
            )
    return FaultsInfo(
        scheduled=scheduled,
        scheduled_source=LineRef(path=r.spec_rel) if r.spec_rel else None,
        spec_at_run_commit=spec_state,
        spec_at_run_commit_reason=spec_reason,
        alignment=alignment,
        faultd_events=events,
        clock_note=FAULT_CLOCK_NOTE,
    )


def _end_s(data: LoadgenData) -> float:
    ends = [p.end_s for p in data.phases] + ([data.measured.end_s] if data.measured else [])
    return max(ends) if ends else 0.0


def series(repo: Repo, run_id: str, metric: Literal["p99", "p50"], bin_s: int) -> Series:
    log = SourceLog()
    loc = locate(repo, log, run_id)
    meta = run_meta(loc)
    names, slos = class_order(repo, log, loc)
    faults = faults_info(repo, log, loc)
    data = loadgen_data(repo, log, loc)
    classes_out: list[ClassSeries] = []
    totals: list[ClassQuantiles] = []
    if data.reason is None and data.t0_us is not None:
        present = sorted({r.cls for r in data.records})
        ordered = [c for c in names if c in present] + [c for c in present if c not in names]
        points = bins(data.records, data.t0_us, bin_s, _end_s(data), metric, ordered)
        for cls in ordered:
            classes_out.append(
                ClassSeries(
                    class_name=cls,
                    slo_ms=slos.get(cls),
                    points=[
                        SeriesPoint(
                            t_start_s=p.t_start_s,
                            t_end_s=p.t_end_s,
                            value_us=p.value_us,
                            value_ms=p.value_us / 1000 if p.value_us is not None else None,
                            n_2xx=p.n_2xx,
                            n_non2xx=p.n_non2xx,
                            p99_equals_max=p.p99_equals_max,
                            reason=None
                            if p.value_us is not None
                            else "no 2xx responses in this bin",
                        )
                        for p in points[cls]
                    ],
                )
            )
        window = (data.measured.start_s, data.measured.end_s) if data.measured else None
        scopes: list[tuple[Literal["run", "measured_window"], list[Quantiles]]] = [
            ("run", quantiles(data.records, ordered)),
            (
                "measured_window",
                quantiles(data.records, ordered, data.t0_us, window) if window else [],
            ),
        ]
        for scope, values in scopes:
            totals += [
                ClassQuantiles(
                    class_name=q.cls,
                    scope=scope,
                    n_2xx=q.n_2xx,
                    n_non2xx=q.n_non2xx,
                    p50_latency_us_2xx=q.p50_us,
                    p99_latency_us_2xx=q.p99_us,
                )
                for q in values
            ]
    reason = data.reason
    if reason is None and data.bad_records:
        reason = f"{data.bad_records} request records were not valid and were skipped"
    return Series(
        generated_at=repo.now(),
        sources=log.list(),
        run=meta,
        availability="available" if data.reason is None else "unavailable",
        reason=reason,
        metric=metric,
        bin_s=bin_s,
        method=METHOD,
        clock=CLOCK_NOTE,
        t0_us=data.t0_us,
        phases=data.phases,
        measured_window=data.measured,
        classes=classes_out,
        totals=totals,
        faults=faults,
        raw=data.checks[0],
    )


def share_view(repo: Repo, run_id: str, window_s: int) -> Share:
    log = SourceLog()
    loc = locate(repo, log, run_id)
    meta = run_meta(loc)
    names, _ = class_order(repo, log, loc)
    data = loadgen_data(repo, log, loc)
    windows: list[ShareWindow] = []
    whole: list[ShareClass] = []
    pods: list[str] = []
    fair: float | None = None
    if data.reason is None and data.t0_us is not None:
        present = sorted({r.cls for r in data.records})
        ordered = [c for c in names if c in present] + [c for c in present if c not in names]
        result = share(data.records, data.t0_us, window_s, _end_s(data), ordered)
        pods, fair = result.pods, result.fair
        columns = pods + ([UNKNOWN_POD] if any(not r.pod for r in data.records) else [])

        def classes_of(rows: list[ShareRow]) -> list[ShareClass]:
            out: list[ShareClass] = []
            for row in rows:
                cells = []
                for pod in columns:
                    count = row.counts.get(pod, 0)
                    frac = count / row.total if row.total else None
                    cells.append(
                        ShareCell(
                            pod=pod,
                            count=count,
                            frac=frac,
                            deviates_gt_50pct=deviates(frac, fair) if pod != UNKNOWN_POD else None,
                        )
                    )
                out.append(ShareClass(class_name=row.cls, total=row.total, cells=cells))
            return out

        windows = [
            ShareWindow(t_start_s=start, t_end_s=end, classes=classes_of(list(rows)))
            for start, end, rows in result.windows
        ]
        whole = classes_of(list(result.whole))
    return Share(
        generated_at=repo.now(),
        sources=log.list(),
        run=meta,
        availability="available" if data.reason is None else "unavailable",
        reason=data.reason,
        window_s=window_s,
        method=SHARE_METHOD,
        pods=pods,
        n_pods=len(pods),
        fair_share_frac=fair,
        windows=windows,
        whole_run=whole,
        raw=data.checks[0],
    )


class CurrentRunView:
    """GET /v1/runs/current with a short TTL (1 s) for the live source."""

    def __init__(self, repo: Repo) -> None:
        self.repo = repo
        self.cache = TTLCache(repo.settings.current_run_ttl_s)

    def get(self) -> CurrentRun:
        return self.cache.get(self._compute)

    def _compute(self) -> CurrentRun:
        repo = self.repo
        log = SourceLog()
        found: list[tuple[str, str, dict[str, object]]] = []
        for rel in repo.files.glob("experiments/*/raw/*/run.json"):
            loaded = repo.json(rel)
            if loaded is None:
                continue
            run = as_dict(loaded[0])
            start = runner_wall(run.get("start"))
            found.append((start.value if start else "", rel, run))
        found.sort(reverse=True)
        running = [f for f in found if f[2].get("status") == "running"]
        chosen = running[0] if running else (found[0] if found else None)
        if chosen is None:
            return CurrentRun(
                generated_at=repo.now(),
                sources=log.list(),
                state="idle",
                run=None,
                last_run=None,
                t_elapsed_s=None,
                t_elapsed_note=ELAPSED_NOTE,
                t_elapsed_reason="no run.json on this machine",
                t_planned_s=None,
                faults=[],
                reason="no run.json found under experiments/*/raw/ (raw run data is git-ignored)",
            )
        run_id = chosen[1].split("/")[-2]
        loc = locate(repo, log, run_id)
        meta = run_meta(loc)
        run_cfg = as_dict((loc.runner.spec or {}).get("run"))
        parts = [as_float(run_cfg.get(k)) for k in ("warmup_s", "measure_s", "cooldown_s")]
        planned_s = (
            sum(p for p in parts if p is not None) if all(p is not None for p in parts) else None
        )
        info = faults_info(repo, log, loc)
        elapsed: float | None = None
        elapsed_reason: str | None = None
        if running:
            host = as_dict(loc.run.get("host"))
            start = meta.start
            if host.get("hostname") != socket.gethostname():
                elapsed_reason = "the run's host is not the API host; wall clocks are not compared"
            elif start is None:
                elapsed_reason = "run.json has no runner_wall start"
            else:
                began = datetime.fromisoformat(start.value.replace("Z", "+00:00"))
                elapsed = (wall_now() - began).total_seconds()
        else:
            elapsed_reason = "no run in progress"
        return CurrentRun(
            generated_at=repo.now(),
            sources=log.list(),
            state="running" if running else "idle",
            run=meta if running else None,
            last_run=None if running else meta,
            t_elapsed_s=elapsed,
            t_elapsed_note=ELAPSED_NOTE,
            t_elapsed_reason=elapsed_reason,
            t_planned_s=planned_s,
            faults=info.scheduled,
            reason=None,
        )
