"""GET /v1/overview: repository state, milestones, gates, Gate A, hosts, latest runs, evidence."""

from __future__ import annotations

import sys
import types
from collections import Counter
from pathlib import Path
from typing import Protocol, cast

from console.api import gitinfo
from console.api.core import EVIDENCE_LEVELS, evidence_info, iso_utc, redact
from console.api.experiments import (
    as_dict,
    as_int,
    as_str,
    attempts,
    load_runner,
    runner_ids,
    summaries,
)
from console.api.milestones import (
    GATE_SPECS,
    GateSpec,
    ResolvedMilestone,
    blocking_quote,
    find_quote,
    first_open,
    gate_state,
    measurement_host_records,
    resolve_milestones,
)
from console.api.models import (
    Evidence,
    EvidenceCount,
    Gate,
    GateA,
    GateMilestone,
    GateQuote,
    GateTest,
    Host,
    HostObserved,
    IndexLink,
    LineRef,
    Milestone,
    OriginMain,
    Overview,
    RecordQuote,
    RepoHead,
    RepoState,
    RootIndex,
    RunAttempt,
    Source,
    TimeStamp,
)
from console.api.records import TRACKER, GateRow, Tracker
from console.api.repo import Repo, SourceLog

GATE_A_DIR = "experiments/gate-a"
TALLY = f"{GATE_A_DIR}/tally.py"


class _Note(Protocol):
    @property
    def pid(self) -> str: ...


class _Tally(Protocol):
    notes: list[_Note]
    errors: dict[str, str]

    @property
    def counted(self) -> list[_Note]: ...

    @property
    def passes(self) -> int: ...

    @property
    def verdict(self) -> str: ...


def _load_tally(path: Path) -> types.ModuleType:
    """Load experiments/gate-a/tally.py from source without writing bytecode (read-only)."""
    name = "graybench_console_gate_a_tally"
    cached = sys.modules.get(name)
    if cached is not None and getattr(cached, "__file__", None) == str(path):
        return cached
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module  # dataclasses resolve annotations through sys.modules
    code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
    exec(code, module.__dict__)  # noqa: S102 - the repository's own tally script
    return module


def gate_a(repo: Repo, log: SourceLog) -> GateA:
    tally_path = repo.files.path(TALLY)
    notes_dir = repo.files.path(f"{GATE_A_DIR}/notes")
    snap = repo.files.snapshot(TALLY)
    note_files = len(list(notes_dir.glob("P*.md"))) if notes_dir.is_dir() else 0
    if snap is None or not notes_dir.is_dir():
        return GateA(
            notes_dir=f"{GATE_A_DIR}/notes",
            note_files=note_files,
            complete_in_persona=0,
            required=8,
            pass_threshold=5,
            passes=0,
            verdict="NOT EVALUATED (tally.py or notes/ missing)",
            errors={},
            evidence=evidence_info("SRC"),
            source=LineRef(path=TALLY),
        )
    log.file(snap, "SRC", "Gate A tally over notes/P*.md (never private/)")
    module = _load_tally(tally_path)
    result = cast(_Tally, module.tally(notes_dir))
    return GateA(
        notes_dir=f"{GATE_A_DIR}/notes",
        note_files=note_files,
        complete_in_persona=len(result.counted),
        required=int(module.REQUIRED),
        pass_threshold=int(module.THRESHOLD),
        passes=int(result.passes),
        verdict=str(result.verdict),
        errors={str(k): str(v) for k, v in result.errors.items()},
        evidence=evidence_info("SRC"),
        source=LineRef(path=TALLY),
    )


def repo_state(repo: Repo, log: SourceLog) -> RepoState:
    info = gitinfo.repo_info(repo.settings.root, repo.settings.git_timeout_s)
    head = None
    if info.head is not None:
        head = RepoHead(
            sha=info.head.sha,
            sha_short=info.head.sha[:7],
            subject=redact(info.head.subject, repo.settings.root),
            committed_at=TimeStamp(value=info.head.committed_at, clock="git_committer"),
        )
        log.add(
            Source(
                kind="git",
                path="git log -1 (HEAD)",
                commit=info.head.sha,
                evidence="SRC",
                observed_at=repo.now(),
            )
        )
    origin = None
    if info.origin_sha:
        origin = OriginMain(
            sha=info.origin_sha,
            sha_short=info.origin_sha[:7],
            as_of="the last fetch (the API never contacts the remote)",
            fetched_at=TimeStamp(value=iso_utc(info.fetched_at), clock="file_mtime")
            if info.fetched_at
            else None,
            ahead=info.ahead,
            behind=info.behind,
        )
    return RepoState(
        branch=info.branch,
        head=head,
        dirty=None if info.dirty_paths is None else info.dirty_paths > 0,
        dirty_paths=info.dirty_paths,
        origin_main=origin,
        reason="; ".join(info.problems) or None,
    )


def root_index(repo: Repo, api_version: str, description: str) -> RootIndex:
    """GET /: name, HEAD commit and links (the API, its documents and the web console)."""
    log = SourceLog()
    state = repo_state(repo, log)
    settings = repo.settings
    return RootIndex(
        generated_at=repo.now(),
        sources=log.list(),
        name="GrayBench Console API",
        description=description,
        api_version=api_version,
        head=state.head,
        head_reason=None if state.head else state.reason or "git HEAD not readable",
        links=[
            IndexLink(rel="docs", href="/docs", title="Interactive API documentation (local)"),
            IndexLink(rel="openapi", href="/openapi.json", title="OpenAPI document"),
            IndexLink(rel="overview", href="/v1/overview", title="Overview: gates, milestones"),
        ],
        web_console=[
            IndexLink(rel="web-dev", href=settings.web_dev_url, title="make console-web"),
            IndexLink(rel="web-preview", href=settings.web_preview_url, title="make console"),
        ],
    )


def hosts_view(repo: Repo, log: SourceLog, runs: list[RunAttempt]) -> list[Host]:
    loaded = repo.tracker()
    d042 = loaded[0].decision("D-042") if loaded else None
    record = None
    if d042 is not None:
        record = RecordQuote(
            record="D-042",
            quote=d042.decision,
            source=LineRef(path=TRACKER, line=d042.line),
        )
    observed = None
    for attempt in runs:
        if attempt.run_json is None:
            continue
        run = repo.json(attempt.run_json)
        host = as_dict(run[0]).get("host") if run else None
        item = as_dict(host)
        if item:
            observed = HostObserved(
                run_id=attempt.run_id,
                label=as_str(item.get("label")),
                os=as_str(item.get("os")),
                cpu_count=as_int(item.get("cpu_count")),
                docker_cpus=as_int(item.get("docker_cpus")),
                docker_memory_bytes=as_int(item.get("docker_memory_bytes")),
            )
            break
    related = measurement_host_records(loaded[0]) if loaded else []
    return [
        Host(
            role="development",
            declared=record is not None,
            label="development host (D-042)" if record else None,
            record=record,
            observed=observed,
            reason=None if record else "D-042 not found in the decision log",
            related_records=[],
        ),
        Host(
            role="measurement",
            declared=False,
            label=None,
            record=RecordQuote(
                record="D-042",
                quote=blocking_quote(d042) or "",
                source=LineRef(path=TRACKER, line=d042.line),
            )
            if d042 is not None and blocking_quote(d042)
            else None,
            observed=None,
            reason="none declared: no D-row after D-042 declares a measurement host"
            if not related
            else "see the related records (a later D-row mentions a measurement host)",
            related_records=related,
        ),
    ]


def _quotes(repo: Repo, log: SourceLog, spec: GateSpec) -> list[GateQuote]:
    out: list[GateQuote] = []
    for q in spec.quotes:
        loaded = repo.text(q.path)
        line = None
        if loaded is not None:
            log.file(loaded[1], "SRC")
            line = find_quote(loaded[0], q)
        note = q.note
        if line is None:
            missing = f"not found in {q.path} (the record no longer contains this text)"
            note = f"{missing}; {note}" if note else missing
        out.append(
            GateQuote(
                role=q.role,
                record=q.record,
                authority=q.authority,
                quote=q.needle if line is not None else None,
                source=LineRef(path=q.path, line=line),
                note=note,
            )
        )
    return out


def _section4(row: GateRow | None) -> list[GateQuote]:
    if row is None:
        return []
    source = LineRef(path=TRACKER, line=row.line)
    return [
        GateQuote(
            role="fails_when",
            record="tracker §4 'Fails when'",
            authority="progress-tracker.md (domain-binding)",
            quote=row.fails_when,
            source=source,
            note="the gate passes when this does not hold",
        ),
        GateQuote(
            role="consequence",
            record="tracker §4 'Then'",
            authority="progress-tracker.md (domain-binding)",
            quote=row.then,
            source=source,
            note=None,
        ),
    ]


def build_gate(
    repo: Repo,
    log: SourceLog,
    tracker: Tracker,
    resolved: list[ResolvedMilestone],
    spec: GateSpec,
    row: GateRow | None,
    state_gate_a: GateA,
) -> Gate | None:
    """One gate from its records; status from milestone rows and quoted blocking records only."""
    if spec.tracker_row and row is None:
        return None
    by_id = {m.id: m for m in resolved}
    blocks: list[RecordQuote] = []
    for record_id in spec.blocked_by:
        decision = tracker.decision(record_id)
        quote = blocking_quote(decision) if record_id == "D-042" else None
        if decision is not None and quote is not None:
            blocks.append(
                RecordQuote(
                    record=record_id,
                    quote=quote,
                    source=LineRef(path=TRACKER, line=decision.line),
                )
            )
    state = gate_state(spec, resolved, bool(blocks))
    quotes = _quotes(repo, log, spec) + _section4(row)
    at = {a.id: a for a in tracker.acceptance}
    tests = [
        GateTest(
            id=test_id,
            status=at[test_id].status if test_id in at else None,
            evidence=at[test_id].evidence if test_id in at else None,
            source=LineRef(path=TRACKER, line=at[test_id].line) if test_id in at else None,
        )
        for test_id in spec.tests
    ]
    reason = _short_reason(spec, state.status, resolved, blocks, tests, state_gate_a, tracker)
    first = next((q for q in quotes if q.quote is not None), None)
    return Gate(
        id=spec.id,
        fails_when=row.fails_when if row else None,
        then=row.then if row else None,
        source=LineRef(path=TRACKER, line=row.line)
        if row
        else first.source
        if first
        else LineRef(path=TRACKER),
        status=state.status,
        status_reason=state.reason,
        reason=reason,
        timing=[q for q in quotes if q.role == "timing"],
        pass_rule=[q for q in quotes if q.role in ("pass", "fails_when")],
        consequence=[q for q in quotes if q.role == "consequence"],
        tests=tests,
        milestones=[
            GateMilestone(
                id=m,
                status=by_id[m].status if m in by_id else None,
                source=LineRef(path=TRACKER, line=by_id[m].line) if m in by_id else None,
            )
            for m in spec.milestones
        ],
        mapping=spec.mapping,
        blocked_by=blocks if state.status == "blocked" else [],
    )


def _short_reason(
    spec: GateSpec,
    status: str,
    resolved: list[ResolvedMilestone],
    blocks: list[RecordQuote],
    tests: list[GateTest],
    state_gate_a: GateA,
    tracker: Tracker,
) -> str:
    """The short reason shown next to the status; every part comes from a record."""
    if status == "blocked" and blocks:
        hosts = measurement_host_records(tracker)
        why = "no measurement host declared" if not hosts else f"see {', '.join(hosts)}"
        return f"{blocks[0].record}: {why}"
    if status == "decided":
        return "every mapped milestone is done; outcome in a D-row"
    parts: list[str] = []
    if spec.id == "G-A":
        parts.append(
            f"{state_gate_a.complete_in_persona} of {state_gate_a.required} interviews "
            f"coded; pass needs ≥ {state_gate_a.pass_threshold} (tally.py)"
        )
    if tests:
        passed = sum(1 for t in tests if (t.status or "").upper().startswith("PASS"))
        parts.append(f"{passed} of {len(tests)} prerequisite tests passed")
    by_id = {m.id: m for m in resolved}
    done = sum(1 for m in spec.milestones if m in by_id and by_id[m].status.startswith("done"))
    opened = first_open(spec, resolved)
    if spec.id != "G-A":
        text = f"{done} of {len(spec.milestones)} mapped milestones done"
        parts.append(f"{text} ({opened})" if opened else text)
    return "; ".join(parts)


def overview(repo: Repo) -> Overview:
    log = SourceLog()
    loaded = repo.tracker()
    milestones: list[Milestone] = []
    gates: list[Gate] = []
    if loaded is not None:
        tracker, snap = loaded
        log.file(snap, "SRC")
        resolved = resolve_milestones(tracker)
        milestones = [
            Milestone(
                id=m.id,
                label=m.label,
                title=m.title,
                status=m.status,
                evidence=m.evidence,
                evidence_levels=[cast(Evidence, x) for x in m.levels],
                date=m.date,
                commit=m.commit,
                origin="status_log" if m.origin == "status_log" else "tracker_section_2",
                source=LineRef(path=TRACKER, line=m.line),
            )
            for m in resolved
        ]
        state_gate_a = gate_a(repo, log)
        rows = {g.id: g for g in tracker.gates}
        for spec in GATE_SPECS:
            built = build_gate(repo, log, tracker, resolved, spec, rows.get(spec.id), state_gate_a)
            if built is not None:
                gates.append(built)
    else:
        state_gate_a = gate_a(repo, log)
    runs: list[RunAttempt] = []
    for exp_id in runner_ids(repo):
        runs += attempts(repo, load_runner(repo, log, exp_id))
    dated = [r for r in runs if r.start is not None]
    undated = [r for r in runs if r.start is None]
    dated.sort(key=lambda r: r.start.value if r.start else "", reverse=True)
    latest = (dated + list(reversed(undated)))[:5]
    latest_reason = None
    if not runs:
        latest_reason = "no run attempts recorded on this machine (raw/state.jsonl absent or empty)"
    elif undated:
        latest_reason = "some attempts have no local run.json (raw run data is git-ignored)"
    experiments = summaries(repo, log)
    exp_levels = Counter(e.evidence.level for e in experiments)
    ms_levels: Counter[str] = Counter()
    for m in milestones:
        for level in set(m.evidence_levels):
            ms_levels[level] += 1
    counts = [
        EvidenceCount(
            level=level,
            label=evidence_info(level).label,
            milestones=ms_levels.get(level, 0),
            experiments=exp_levels.get(level, 0),
        )
        for level in EVIDENCE_LEVELS
        if ms_levels.get(level, 0) or exp_levels.get(level, 0)
    ]
    state_repo = repo_state(repo, log)
    hosts = hosts_view(repo, log, dated)
    return Overview(
        generated_at=repo.now(),
        sources=log.list(),
        repo=state_repo,
        milestones=milestones,
        gates=gates,
        gate_a=state_gate_a,
        hosts=hosts,
        latest_runs=latest,
        latest_runs_reason=latest_reason,
        evidence_counts=counts,
    )
