"""GET /v1/audit: an append-only timeline of records, run attempts, faults and freezes.

Decisions and Status-log rows are served verbatim (local paths and faultd admin details redacted).
Times keep the clock they were recorded on; they are ordered, never subtracted across clocks.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from console.api.core import evidence_info, redact
from console.api.experiments import (
    SIMS,
    as_dict,
    as_float,
    as_list,
    as_str,
    attempts,
    load_runner,
    runner_ids,
    runner_wall,
)
from console.api.models import (
    Audit,
    AuditEvent,
    AuditFilters,
    Evidence,
    LineRef,
    PlannedType,
    TimeStamp,
)
from console.api.planned import planned
from console.api.repo import Repo, SourceLog

EVENT_TYPES = ("decision", "status", "run_attempt", "fault", "freeze")
PLANNED_TYPES: dict[str, str] = {
    "exclusion": "picker_events",
    "recovery": "picker_events",
    "cap_release": "picker_events",
    "mode_change": "mode_change",
}
COVERAGE = [
    " ".join(
        (
            "Decisions: progress-tracker.md §8 (D-001…D-005) and the decision-log continuation",
            "(D-012…D-020 as copied, R-001…R-022, D-021 onward); D-006…D-011 from",
            "docs/final-package/16_… §1, which the tracker does not copy. Decision and",
            "Status-log times are record dates (no time of day).",
        )
    ),
    " ".join(
        (
            "Run attempts and faults come from the git-ignored raw run data on this machine;",
            "on a fresh clone they are absent (the tracked raw/manifest.json still lists the",
            "files).",
        )
    ),
    " ".join(
        (
            "Fault events are the runner's faultd acknowledgements (runner wall clock); the",
            "faultd log itself (pod clock) is served with each run's series.",
        )
    ),
    "Picker events (exclusion, recovery, cap_release, mode_change) are planned: no picker exists.",
]


class AuditQueryError(ValueError):
    """A filter value is not valid."""


@dataclass(frozen=True)
class _Event:
    sort_key: str
    order: int
    event: AuditEvent
    run_id: str | None


def _record_date(value: str | None) -> TimeStamp | None:
    return TimeStamp(value=value, clock="record_date") if value else None


def _sort_key(value: str | None) -> str:
    """UTC ISO text for ordering: dates sort at 00:00 UTC; unknown times sort last."""
    if not value:
        return ""
    text = value.strip()
    parsed: datetime | None = None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = datetime.strptime(text, "%Y-%m-%d %H:%M:%S %z")
        except ValueError:
            return ""
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")


def parse_since(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    key = _sort_key(value)
    if not key:
        raise AuditQueryError(f"since: expected an ISO 8601 date or date-time, got {value!r}")
    return key


def parse_types(value: str | None) -> list[str]:
    if not value:
        return []
    types = [t.strip() for t in value.split(",") if t.strip()]
    unknown = [t for t in types if t not in EVENT_TYPES and t not in PLANNED_TYPES]
    if unknown:
        allowed = ", ".join((*EVENT_TYPES, *PLANNED_TYPES))
        raise AuditQueryError(f"type: unknown {unknown}; allowed: {allowed}")
    return types


def _decision_events(repo: Repo, log: SourceLog) -> list[_Event]:
    out: list[_Event] = []
    root = repo.settings.root
    loaded = repo.tracker()
    rows = []
    if loaded is not None:
        log.file(loaded[1], "SRC")
        rows = list(loaded[0].decisions)
    present = {row.id for row in rows}
    doc = repo.doc16()
    if doc is not None:
        extra = [row for row in doc[0] if row.id not in present]
        if extra:
            log.file(doc[2], "SRC")
        rows += extra
    for order, row in enumerate(rows):
        details = redact(row.decision, root)
        if row.evidence:
            details += f" — Evidence: {redact(row.evidence, root)}"
        if row.supersedes:
            details += f" — Supersedes: {redact(row.supersedes, root)}"
        if row.reversible:
            details += f" — Reversible: {row.reversible}"
        out.append(
            _Event(
                _sort_key(row.date),
                order,
                AuditEvent(
                    time=_record_date(row.date),
                    type="decision",
                    subject=row.id,
                    details=details,
                    actor=None,
                    evidence=evidence_info("SRC"),
                    source_ref=LineRef(path=row.path, line=row.line),
                ),
                None,
            )
        )
    return out


def _status_events(repo: Repo) -> list[_Event]:
    loaded = repo.tracker()
    if loaded is None:
        return []
    out: list[_Event] = []
    for order, row in enumerate(loaded[0].status_rows):
        details = f"{row.status} — Evidence: {redact(row.evidence, repo.settings.root)}"
        if row.commit:
            details += f" — Commit: {row.commit}"
        out.append(
            _Event(
                _sort_key(row.date),
                order,
                AuditEvent(
                    time=_record_date(row.date),
                    type="status",
                    subject=row.task,
                    details=details,
                    actor=None,
                    evidence=evidence_info("SRC"),
                    source_ref=LineRef(path="progress-tracker.md", line=row.line),
                ),
                None,
            )
        )
    return out


def _run_events(repo: Repo, log: SourceLog) -> list[_Event]:
    out: list[_Event] = []
    order = 0
    for exp_id in runner_ids(repo):
        runner = load_runner(repo, log, exp_id)
        for attempt in attempts(repo, runner):
            key = f"{attempt.scenario}/{attempt.arm}/{attempt.seed}"
            details = f"{attempt.experiment_id} {key}: {attempt.status}"
            if attempt.failure_reason:
                details += f" — {attempt.failure_reason}"
            if attempt.run_json_reason:
                details += f" — {attempt.run_json_reason}"
            out.append(
                _Event(
                    _sort_key(attempt.start.value if attempt.start else None),
                    order,
                    AuditEvent(
                        time=attempt.start,
                        type="run_attempt",
                        subject=attempt.run_id,
                        details=details,
                        actor="runner",
                        evidence=attempt.evidence,
                        source_ref=attempt.state_line or LineRef(path=runner.folder),
                    ),
                    attempt.run_id,
                )
            )
            order += 1
            run = runner.runs.get(attempt.run_id)
            for alignment in as_list(run.get("fault_alignment")) if run else []:
                item = as_dict(alignment)
                fault = as_str(item.get("fault")) or "fault"
                for edge, wall_key, error_key in (
                    ("start", "actual_start_wall", "start_alignment_error_ms"),
                    ("stop", "actual_stop_wall", "stop_alignment_error_ms"),
                ):
                    wall = runner_wall(item.get(wall_key))
                    error_ms = as_float(item.get(error_key))
                    text = f"{fault} {edge} acknowledged by faultd (2xx)"
                    if error_ms is not None:
                        text += (
                            f"; alignment error {error_ms:.1f} ms vs the schedule "
                            "(runner monotonic clock)"
                        )
                    out.append(
                        _Event(
                            _sort_key(wall.value if wall else None),
                            order,
                            AuditEvent(
                                time=wall,
                                type="fault",
                                subject=f"{attempt.run_id} {fault} {edge}",
                                details=text,
                                actor="runner",
                                evidence=evidence_info("K8S-dev"),
                                source_ref=LineRef(path=attempt.run_json or runner.folder),
                            ),
                            attempt.run_id,
                        )
                    )
                    order += 1
    return out


def _freeze_events(repo: Repo, log: SourceLog) -> list[_Event]:
    stamps: list[tuple[str, Evidence]] = [
        (rel, "SRC")
        for exp_id in runner_ids(repo)
        for rel in repo.files.glob(f"experiments/{exp_id}/FREEZE*.json")
    ]
    seen: set[str] = set()
    for d in SIMS.values():
        if d.freeze not in seen:
            stamps.append((d.freeze, "SIM"))
            seen.add(d.freeze)
    stamps.append(("sim/gb5/PREREG5_STAMP.json", "SIM"))
    out: list[_Event] = []
    for order, (rel, evidence) in enumerate(stamps):
        loaded = repo.json(rel)
        if loaded is None:
            continue
        data = as_dict(loaded[0])
        log.file(loaded[1], evidence)
        written = as_str(data.get("written")) or as_str(data.get("frozen_at"))
        note = as_str(data.get("note")) or as_str(data.get("status")) or ""
        out.append(
            _Event(
                _sort_key(written),
                order,
                AuditEvent(
                    time=_record_date(written),
                    type="freeze",
                    subject=rel,
                    details=redact(note, repo.settings.root),
                    actor=None,
                    evidence=evidence_info(evidence),
                    source_ref=LineRef(path=rel),
                ),
                None,
            )
        )
    return out


def audit(repo: Repo, type_filter: str | None, since: str | None, run: str | None) -> Audit:
    types = parse_types(type_filter)
    since_key = parse_since(since)
    log = SourceLog()
    wanted = set(types) if types else set(EVENT_TYPES)
    events: list[_Event] = []
    if "decision" in wanted:
        events += _decision_events(repo, log)
    if "status" in wanted:
        events += _status_events(repo)
    if wanted & {"run_attempt", "fault"}:
        events += [e for e in _run_events(repo, log) if e.event.type in wanted]
    if "freeze" in wanted:
        events += _freeze_events(repo, log)
    if since_key is not None:
        events = [e for e in events if e.sort_key and e.sort_key >= since_key]
    if run:
        events = [e for e in events if e.run_id == run]
    # Newest first; on the same time, decision before status before runs, and later rows first.
    rank = {t: i for i, t in enumerate(EVENT_TYPES)}
    events.sort(key=lambda e: (e.sort_key, -rank.get(e.event.type, 99), e.order), reverse=True)
    planned_types = [
        PlannedType(type=name, planned=planned(repo, log, key))
        for name, key in PLANNED_TYPES.items()
    ]
    return Audit(
        generated_at=repo.now(),
        sources=log.list(),
        events=[e.event for e in events],
        total=len(events),
        filters=AuditFilters(type=types, since=since, run=run),
        types_available=list(EVENT_TYPES),
        planned_types=planned_types,
        coverage_notes=COVERAGE,
    )
